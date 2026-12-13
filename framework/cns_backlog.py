"""Atomic cross-epic card promotion and backlog reconciliation for EOS.

Pure Python 3.9+ stdlib + PyYAML (via ``cns_config``) + sibling EOS modules.
Zero network imports, zero ``shell=True``, and NEVER nests ``epic_lock`` with
``board_lock``.
"""

from __future__ import annotations

import contextlib
import re
from pathlib import Path
from typing import Any

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_board
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_board

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy

try:
    import cns_security
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_security


BACKLOG_PROMOTION_GATE_VERDICTS: tuple[str, ...] = (
    "ok",
    "error_unclosed_promoted_source",
    "error_mismatched_promotion_link",
    "error_stale_watchlist_reference",
    "warn_shipped_backlog_overlap",
)

_PROMOTABLE_STATUSES: frozenset[str] = frozenset({"deferred", "todo"})

_IDE_ID_RE = re.compile(r"\b(IDE-\d+(?:-[A-Za-z0-9]+)?)\b")
_CARD_REF_IN_PROSE_RE = re.compile(r"\b(?:EPIC_\d+_[A-Z0-9]{3}/)?(IDE-\d+(?:-[A-Za-z0-9]+)?)\b")
_WORD_RE = re.compile(r"[a-z0-9]{4,}")

_GENERIC_TAGS: frozenset[str] = frozenset({
    "idea",
    "viral",
    "next-release",
    "eos",
    "ux",
    "cli",
    "docs",
    "testing",
    "module",
    "rules",
    "dashboard",
    "security",
    "mcp",
    "github",
    "plugins",
    "integration",
    "integrations",
    "worktree",
    "verification",
    "skeptic",
    "governance",
    "concurrency",
    "coordination",
    "onboarding",
    "metaswarm",
    "growth",
    "community",
    "ai",
    "agent",
    "agents",
    "multi-agent",
    "hygiene",
    "i18n",
    "visual-qa",
    "verifier",
    "formal-gate",
    "handbook",
    "cookbook",
    "assistant-knowledge",
    "changelog",
})

_TITLE_STOPWORDS: frozenset[str] = frozenset({
    "with",
    "from",
    "into",
    "that",
    "this",
    "your",
    "only",
    "over",
    "under",
    "across",
    "first",
    "class",
    "local",
    "cross",
    "multi",
    "agent",
    "agents",
    "optional",
    "line",
    "check",
    "gate",
    "audit",
    "sync",
    "auto",
    "next",
    "release",
    "build",
    "view",
    "viewer",
    "panel",
    "system",
    "engine",
    "bridge",
    "bridges",
    "pack",
    "tool",
    "tools",
    "command",
    "commands",
    "integration",
    "integrations",
    "feature",
    "features",
    "workflow",
    "workflows",
    "guard",
    "guards",
    "guardrails",
    "epic",
    "card",
    "cards",
    "mode",
    "rule",
    "rules",
    "file",
    "files",
    "support",
    "native",
    "strict",
    "strictly",
    "live",
    "zero",
    "based",
    "driven",
    "canonical",
    "assistant",
    "knowledge",
    "handbook",
    "cookbook",
    "changelog",
    "language",
    "visual",
    "chrome",
    "cold",
    "verifier",
    "verification",
    "formal",
})

_NEGATED_CITE_CONTEXT_RE = re.compile(
    r"(?:not\s+in\s+scope|out\s+of\s+scope|remains?\s+deferred|stay(?:s|ed)?\s+deferred|"
    r"still\s+deferred|excluded|vs\.?\s+commercial|\bboundary\b|undecided|separate\s+from)",
    re.IGNORECASE,
)


def evaluate_backlog_promotion_gate(
    src_is_open: bool,
    has_moved_to: bool,
    dest_has_promoted_from: bool,
    dest_epic_complete: bool,
    links_match: bool,
    watchlist_stale: bool,
) -> str:
    """Pure finite decision gate for cross-epic backlog promotion & reconciliation.

    Auto-exported to Lean 4 (``CnsFormal/BacklogPromotionGateMatrix.lean``).
    Exact precedence:
      1. ``dest_has_promoted_from and src_is_open`` -> ``"error_unclosed_promoted_source"``
      2. ``(has_moved_to or dest_has_promoted_from) and (not links_match)`` -> ``"error_mismatched_promotion_link"``
      3. ``watchlist_stale`` -> ``"error_stale_watchlist_reference"``
      4. ``src_is_open and dest_epic_complete`` -> ``"warn_shipped_backlog_overlap"``
      5. else -> ``"ok"``
    """
    for name, val in (
        ("src_is_open", src_is_open),
        ("has_moved_to", has_moved_to),
        ("dest_has_promoted_from", dest_has_promoted_from),
        ("dest_epic_complete", dest_epic_complete),
        ("links_match", links_match),
        ("watchlist_stale", watchlist_stale),
    ):
        if not isinstance(val, bool):
            raise TypeError(f"{name} must be bool, got {type(val).__name__}")

    if dest_has_promoted_from and src_is_open:
        return "error_unclosed_promoted_source"
    if (has_moved_to or dest_has_promoted_from) and (not links_match):
        return "error_mismatched_promotion_link"
    if watchlist_stale:
        return "error_stale_watchlist_reference"
    if src_is_open and dest_epic_complete:
        return "warn_shipped_backlog_overlap"
    return "ok"


def _resolve_epic_mod(epic_mod: Any | None = None) -> Any:
    if epic_mod is not None:
        return epic_mod
    try:
        import epic as _epic_mod
        return _epic_mod
    except ImportError:  # pragma: no cover - package-relative fallback
        from . import epic as _epic_mod
        return _epic_mod


def _infer_repo_root(epic: Any, epic_mod: Any) -> Path | None:
    if epic.repo_root is not None:
        return epic.repo_root.resolve()
    root_res = epic.root.resolve()
    if root_res.parent.name == "specs":
        return root_res.parent.parent.resolve()
    if root_res.parent.name == "DEFERRED" and root_res.parent.parent.name == "specs":
        return root_res.parent.parent.parent.resolve()
    return epic_mod.find_repo_root(root_res)


def _discover_all_epics(repo_root: Path, epic_mod: Any) -> list[Any]:
    root = Path(repo_root).expanduser().resolve()
    epics: list[Any] = []
    seen: set[Path] = set()
    meta_dir = next(
        (cand for cand in (root / "_cns", root / "_eos") if (cand / "EPIC.md").is_file() and (cand / "work").is_dir()),
        None,
    )
    if meta_dir is not None:
        try:
            ep = epic_mod.load_epic(root)
            seen.add(ep.root.resolve())
            epics.append(ep)
        except Exception:
            pass
    for ep in epic_mod._iter_repo_epics_for_board(root):
        res = ep.root.resolve()
        if res not in seen:
            seen.add(res)
            epics.append(ep)
    return sorted(epics, key=lambda e: (e.name, str(e.root)))


def _resolve_epic_arg(repo_root: Path, epic_arg: str, epic_mod: Any) -> Any:
    clean = str(epic_arg or "").strip()
    if not clean or "\x00" in clean:
        raise epic_mod.CnsError(f"Invalid epic reference {epic_arg!r}")

    cand = Path(clean).expanduser()
    resolved_cand = cand.resolve() if cand.is_absolute() else (repo_root / cand).resolve()
    if not resolved_cand.is_relative_to(repo_root):
        raise epic_mod.PathContainmentError(
            f"Epic reference {epic_arg!r} resolves outside repository root {repo_root}"
        )

    if (
        (resolved_cand / "_cns" / "work").is_dir()
        or (resolved_cand / "_eos" / "work").is_dir()
        or (resolved_cand.name in ("_cns", "_eos") and (resolved_cand / "work").is_dir())
    ):
        return epic_mod.load_epic(resolved_cand)

    norm = clean.rstrip("/")
    for ep in _discover_all_epics(repo_root, epic_mod):
        if (
            ep.name == norm
            or ep.root.name == norm
            or ep.display(ep.root).rstrip("/") == norm
        ):
            return ep

    folder = epic_mod.find_epic_folder(repo_root, norm)
    if folder is not None and ((folder / "_cns" / "work").is_dir() or (folder / "_eos" / "work").is_dir()):
        return epic_mod.load_epic(folder)

    raise epic_mod.CnsError(f"Epic {epic_arg!r} not found under {repo_root}")


def _extract_body_sections(body: str) -> dict[str, str]:
    """Extract level-2 ``## <Section>`` text blocks from card Markdown body."""
    sections: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []
    for line in body.splitlines():
        m = re.match(r"^##\s+(.+?)\s*#*\s*$", line)
        if m:
            if current_key is not None:
                sections[current_key] = "\n".join(buf).strip()
            current_key = m.group(1).strip().lower()
            buf = []
            continue
        if current_key is not None:
            buf.append(line)
    if current_key is not None:
        sections[current_key] = "\n".join(buf).strip()
    return sections


def _snapshot_epic_files(epic: Any, extra_paths: tuple[Path, ...] = ()) -> dict[Path, bytes | None]:
    """Capture original file bytes (or ``None`` if absent) for atomic rollback."""
    snap: dict[Path, bytes | None] = {}
    targets: list[Path] = list(extra_paths)
    state_path = epic.eos / "STATE.md"
    targets.append(state_path)
    if epic.generated.is_dir():
        for p in sorted(epic.generated.glob("*.md")):
            if p.is_file() and not p.is_symlink():
                targets.append(p)
    for fname in ("LEDGER.md", "DAG.md"):
        targets.append(epic.generated / fname)
    for p in targets:
        res = p.resolve()
        if res in snap:
            continue
        if res.is_file() and not res.is_symlink():
            snap[res] = res.read_bytes()
        elif not res.exists():
            snap[res] = None
    return snap


def _restore_snapshot(snap: dict[Path, bytes | None], repo_root: Path, new_ep_dirs: tuple[Any, ...]) -> None:
    """Restore files to pre-transaction snapshot and remove newly created artifacts."""
    root_res = repo_root.resolve()
    for ep in new_ep_dirs:
        if ep.generated.is_dir():
            for p in sorted(ep.generated.glob("*.md")):
                res = p.resolve()
                if res not in snap and res.is_relative_to(root_res) and res.is_file() and not res.is_symlink():
                    try:
                        res.unlink()
                    except OSError:
                        pass
    for res, orig_bytes in snap.items():
        if not res.is_relative_to(root_res):
            continue
        if orig_bytes is None:
            if res.is_file() and not res.is_symlink():
                try:
                    res.unlink()
                except OSError:
                    pass
        else:
            res.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_text(res, orig_bytes.decode("utf-8"), encoding="utf-8")


def _update_created_card_history(
    dest_path: Path,
    *,
    src_uid: str,
    note: str | None,
) -> None:
    text = dest_path.read_text(encoding="utf-8")
    note_suffix = f" — {note.strip()}" if note and note.strip() else ""
    replacement = f"created (todo); promoted from {src_uid}{note_suffix}."
    updated, count = re.subn(
        r"(?m)^(-\s+\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}\s+ET\s+—\s+)created\s*\(todo\)\.$",
        rf"\g<1>{replacement}",
        text,
        count=1,
    )
    if count == 0:
        updated = text.rstrip("\n") + f"\n- Promoted from {src_uid}{note_suffix}.\n"
    atomic_write_text(dest_path, updated, encoding="utf-8")


_FAST_FILED_TRIAGE_REMINDER = (
    "Source was Fast-filed · Needs Triage: confirm root cause, Acceptance, and owns_paths on the "
    "promoted card (or run `epic.py triage <ID> --acceptance ...`) before claiming it."
)


def promote_card(
    repo_root: Path | str,
    *,
    src_card_id: str,
    from_epic: str,
    to_epic: str,
    new_id: str | None = None,
    stage: str = "S1",
    gate: str | None = None,
    lane: str | None = None,
    note: str | None = None,
    dry_run: bool = False,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Atomically promote a ``deferred``/``todo`` card into another epic.

    Creates the destination ``todo`` card carrying ``promoted_from: "<SRC_EPIC>/<SRC_ID>"``,
    marks the source card ``status: moved`` with ``moved_to: "<DEST_EPIC>/<NEW_ID>"``,
    and re-renders both epics cleanly. Acquires epic locks in deterministic sorted
    path order (never nesting ``epic_lock`` with ``board_lock``). Supports ``dry_run=True``
    with zero filesystem mutations and rolls back cleanly on any failure.
    """
    em = _resolve_epic_mod(epic_mod)
    root = Path(repo_root).expanduser().resolve()

    clean_src_id = str(src_card_id or "").strip()
    if not clean_src_id or "\x00" in clean_src_id or "/" in clean_src_id or "\\" in clean_src_id or ".." in clean_src_id:
        raise em.CnsError(f"Invalid source card ID {src_card_id!r}")

    src_ep = _resolve_epic_arg(root, from_epic, em)
    dest_ep = _resolve_epic_arg(root, to_epic, em)
    if src_ep.root.resolve() == dest_ep.root.resolve() or src_ep.name == dest_ep.name:
        raise em.CnsError(
            f"Cannot promote {clean_src_id} within the same epic {src_ep.name}; --to-epic must be a different epic"
        )

    eff_stages = em._effective_stages(root)
    eff_cid_re = em._effective_card_id_re(root)
    clean_stage = str(stage or "S1").strip().upper()
    if not em._is_valid_stage(clean_stage, eff_stages):
        raise em.CnsError(f"Invalid target stage {stage!r}; expected one of {', '.join(eff_stages)}")

    clean_new_id: str | None = None
    if new_id is not None and str(new_id).strip():
        clean_new_id = str(new_id).strip()
        if "\x00" in clean_new_id or "/" in clean_new_id or "\\" in clean_new_id or ".." in clean_new_id:
            raise em.CnsError(f"Invalid target card ID {new_id!r}")
        if em.D_ID_RE.match(clean_new_id) or not eff_cid_re.match(clean_new_id):
            raise em.CnsError(f"{clean_new_id!r} is not a valid EOS card ID")

    def _prepare_and_validate() -> tuple[Any, Path, str, Path, dict[str, Any]]:
        src_path = src_ep.work / f"{clean_src_id}.md"
        if not src_path.is_file():
            raise em.CnsError(f"Source card {clean_src_id} not found at {src_ep.display(src_path)}")
        src_card = em.parse_card(src_path)
        if src_card.error:
            raise em.CnsError(f"{src_path.name}: {src_card.error}")
        if src_card.status not in _PROMOTABLE_STATUSES:
            raise em.CnsError(
                f"Card {src_ep.name}/{src_card.id} has status {src_card.status!r} and cannot be promoted "
                f"(only {', '.join(sorted(_PROMOTABLE_STATUSES))} cards can be promoted)"
            )
        if em.is_card_claimed(src_card):
            raise em.CardClaimedError(src_card.id, em.claimed_by(src_card) or "active worker")

        dest_cards, dest_errs = em.load_cards(dest_ep)
        if dest_errs:
            raise em.CnsError(f"Cannot load destination epic {dest_ep.name}: {'; '.join(dest_errs[:3])}")

        target_id = clean_new_id or em._next_card_id_unlocked(
            dest_ep,
            clean_stage,
            cards=dest_cards,
            repo_root=root,
        )
        dest_path = dest_ep.work / f"{target_id}.md"
        if dest_path.exists() or target_id in dest_cards:
            raise em.CnsError(f"Target card {dest_ep.name}/{target_id} already exists at {dest_ep.display(dest_path)}")

        sections = _extract_body_sections(src_card.body)
        raw_scope = sections.get("scope", "")
        scope_val = "" if raw_scope == em.PLACEHOLDER_SCOPE else raw_scope
        raw_acc = sections.get("acceptance", "")
        acc_val = None if (not raw_acc or raw_acc == em.PLACEHOLDER_ACCEPTANCE) else raw_acc
        raw_kf = sections.get("key facts", "")
        src_uid = f"{src_ep.name}/{src_card.id}"
        if raw_kf and raw_kf != em.PLACEHOLDER_KEY_FACTS:
            kf_val = f"{raw_kf}\n- Promoted from `{src_uid}`."
        else:
            kf_val = f"- Promoted from `{src_uid}`."

        eff_gate = gate if gate is not None else src_card.opt("gate")
        eff_lane = lane if lane is not None else src_card.opt("lane")
        eff_tags = list(dict.fromkeys(src_card.lst("tags")))

        raw_src_vis = src_card.opt("visibility")
        norm_src_vis = str(raw_src_vis or "").strip().lower() or None
        src_in_private_stream = cns_privacy.is_epic_in_private_stream(root, src_ep.root)
        dest_in_private_stream = cns_privacy.is_epic_in_private_stream(root, dest_ep.root)
        src_matches_private = (
            norm_src_vis in ("private", "local_private")
            or src_in_private_stream
            or cns_privacy.card_matches_private_policy(
                visibility=norm_src_vis,
                stream_id=src_card.opt("stream"),
                tags=eff_tags,
                repo_root=root,
            )
        )
        eff_visibility = "private" if (src_matches_private or dest_in_private_stream) else norm_src_vis
        priv06_split = bool(not src_matches_private and dest_in_private_stream)

        privacy_res = cns_privacy.enforce_card_write_privacy(
            root,
            epic_root=dest_ep.root,
            card_id=target_id,
            visibility=eff_visibility,
            tags=eff_tags,
        )
        if privacy_res.get("decision") == "redirect_to_private_stream":
            raise cns_privacy.PrivacyPolicyError(
                f"Privacy guardrail blocked promoting private card {src_uid!r} into non-private epic "
                f"{dest_ep.name!r}: cross-epic promotion cannot silently redirect across epics.",
                decision="block_private_in_tracked_path",
                details={
                    "src_uid": src_uid,
                    "dest_epic": dest_ep.name,
                    "target_id": target_id,
                    "reasons": privacy_res.get("reasons") or [],
                },
            )

        if not dest_in_private_stream and eff_visibility not in ("private", "local_private", "repo_private", "tracked"):
            cand_meta = {
                "id": target_id,
                "visibility": eff_visibility or "public",
                "depends_on": src_card.lst("depends_on"),
                "spec": src_card.lst("spec"),
                "promoted_from": src_uid,
            }
            cand_body = "\n".join(x for x in (scope_val, acc_val or "", kf_val) if x)
            p6_hits = cns_privacy.check_priv06_references(
                root,
                card_path=dest_path,
                meta=cand_meta,
                body=cand_body,
            )
            if p6_hits:
                raise cns_privacy.PrivacyPolicyError(
                    p6_hits[0]["reason"],
                    decision="PRIV-06",
                    details={"src_uid": src_uid, "dest_epic": dest_ep.name, "priv06": p6_hits},
                )

        src_owns_norm = cns_board.normalize_owned_paths(src_card.lst("owns_paths"))
        src_code_owns = [p for p in src_owns_norm if not cns_security.is_doc_or_spec_path(p, repo_root=root)]
        if src_code_owns:
            all_cfg_streams = cns_privacy._load_all_configured_streams(root)
            dest_stream_hint: dict[str, Any] | str | None = cns_privacy._resolve_stream_for_epic(
                dest_ep.root, root, all_cfg_streams
            )
            if dest_stream_hint is None:
                try:
                    rel_dest = dest_ep.root.resolve().relative_to(root).as_posix().strip("/").lower()
                except Exception:
                    rel_dest = ""
                if dest_ep.root.name.lower() == "inbox" or "/.eos-local/private/inbox" in f"/{rel_dest}":
                    dest_stream_hint = {"id": "inbox", "kind": "triage_inbox", "private": True}
                elif rel_dest.startswith("specs/streams/"):
                    parts = rel_dest.split("/")
                    sid_g = parts[2] if len(parts) >= 3 else "streams"
                    dest_stream_hint = {
                        "id": sid_g,
                        "kind": "epic_stream",
                        "stream_kind": (
                            "standing_stream"
                            if sid_g in cns_config.NON_CODE_STANDING_STREAM_IDS
                            else "delivery_epic"
                        ),
                    }
            if dest_stream_hint is not None:
                dest_ss = cns_config.resolve_stream_settings(dest_stream_hint, repo_root=root)
                if dest_ss.get("skeptic_policy") in ("skip_non_code", "skip"):
                    raise em.CnsError(
                        f"Cannot promote code-owning card {src_uid!r} "
                        f"(code owns_paths: {', '.join(src_code_owns[:3])}) "
                        f"into skip stream {dest_ep.name!r} "
                        f"(skeptic_policy={dest_ss.get('skeptic_policy')})."
                    )

        plan = {
            "src_uid": src_uid,
            "dest_uid": f"{dest_ep.name}/{target_id}",
            "scope": scope_val,
            "acceptance": acc_val,
            "key_facts": kf_val,
            "gate": eff_gate,
            "lane": eff_lane,
            "tags": eff_tags,
            "visibility": eff_visibility,
            "priv06_split": priv06_split,
            "kind": src_card.opt("kind"),
            "severity": src_card.opt("severity"),
            "external_refs": src_card.lst("external_refs") or None,
            "related": src_card.lst("related") or None,
            "created_by": src_card.opt("created_by"),
            "fast_filed_source": src_card.meta.get("fast_filed") is True,
            "source_repo": src_card.opt("source_repo"),
        }
        return src_card, src_path, target_id, dest_path, plan

    if dry_run:
        src_card, src_path, target_id, dest_path, plan = _prepare_and_validate()
        lock_epics = sorted([src_ep, dest_ep], key=lambda e: str(e.root.resolve()))
        return {
            "dry_run": True,
            "src_epic": src_ep.name,
            "src_card_id": src_card.id,
            "src_uid": plan["src_uid"],
            "src_path": src_ep.display(src_path),
            "dest_epic": dest_ep.name,
            "dest_card_id": target_id,
            "dest_uid": plan["dest_uid"],
            "dest_path": dest_ep.display(dest_path),
            "promoted_from": plan["src_uid"],
            "moved_to": None if plan["priv06_split"] else plan["dest_uid"],
            "has_private_companion": bool(plan["priv06_split"]),
            "public_ref": plan["src_uid"] if plan["priv06_split"] else None,
            "stage": clean_stage,
            "gate": plan["gate"],
            "lane": plan["lane"],
            "tags": plan["tags"],
            "visibility": plan["visibility"],
            "title": src_card.title,
            "fast_filed_source": plan["fast_filed_source"],
            "triage_reminder": _FAST_FILED_TRIAGE_REMINDER if plan["fast_filed_source"] else None,
            "lock_order": [str(e.root.resolve()) for e in lock_epics],
        }

    # Acquire locks strictly in deterministic sorted path order (never touching board_lock).
    lock_epics = sorted([src_ep, dest_ep], key=lambda e: str(e.root.resolve()))
    with contextlib.ExitStack() as lock_stack:
        seen_lock_roots: set[Path] = set()
        for ep_item in lock_epics:
            ep_res = ep_item.root.resolve()
            if ep_res not in seen_lock_roots:
                seen_lock_roots.add(ep_res)
                lock_stack.enter_context(em.epic_lock(ep_item))

        src_card, src_path, target_id, dest_path, plan = _prepare_and_validate()

        snap: dict[Path, bytes | None] = {}
        snap.update(_snapshot_epic_files(src_ep, extra_paths=(src_path,)))
        snap.update(_snapshot_epic_files(dest_ep, extra_paths=(dest_path,)))

        try:
            created_path = em.new_card(
                dest_ep,
                target_id,
                src_card.title,
                clean_stage,
                lane=plan["lane"],
                gate=plan["gate"],
                scope=plan["scope"],
                status="todo",
                tags=plan["tags"],
                kind=plan["kind"],
                severity=plan["severity"],
                related=plan["related"],
                external_refs=plan["external_refs"],
                created_by=plan["created_by"],
                acceptance=plan["acceptance"],
                key_facts=plan["key_facts"],
                extra_meta={
                    "promoted_from": plan["src_uid"],
                    **({"source_repo": plan["source_repo"]} if plan["source_repo"] else {}),
                },
                visibility=plan["visibility"],
                allow_redirect=False,
                _locked=True,
                auto_approve_dangerous=False,
            )
            _update_created_card_history(created_path, src_uid=plan["src_uid"], note=note)
            if plan["priv06_split"]:
                em._mutate_card_front_matter_unlocked(
                    dest_ep,
                    target_id,
                    {"public_ref": plan["src_uid"]},
                    f"Recorded one-way PRIV-06 public_ref {plan['src_uid']}",
                    allow_if_claimed=True,
                )

            if plan["priv06_split"]:
                hist_note = "Moved to confidential companion (PRIV-06 opaque reference)"
                if note and note.strip():
                    hist_note = f"{hist_note} — {note.strip()}"
                em._set_status_unlocked(
                    src_ep,
                    src_card.id,
                    "done",
                    hist_note,
                )
                em._mutate_card_front_matter_unlocked(
                    src_ep,
                    src_card.id,
                    {"has_private_companion": True},
                    "Recorded opaque has_private_companion: true (PRIV-06)",
                    allow_if_claimed=True,
                )
            else:
                hist_note = f"Promoted to {plan['dest_uid']}"
                if note and note.strip():
                    hist_note = f"{hist_note} — {note.strip()}"
                em._set_status_unlocked(
                    src_ep,
                    src_card.id,
                    "moved",
                    hist_note,
                    moved_to=plan["dest_uid"],
                )

            if plan["fast_filed_source"]:
                em._mutate_card_front_matter_unlocked(
                    src_ep,
                    src_card.id,
                    {"fast_filed": None},
                    "Cleared fast_filed on promotion (triage continues on the promoted card)",
                    allow_if_claimed=True,
                )
            dest_render_lines = em.render_epic(dest_ep)
            src_render_lines = em.render_epic(src_ep)
        except BaseException:
            _restore_snapshot(snap, root, (src_ep, dest_ep))
            raise

    return {
        "dry_run": False,
        "src_epic": src_ep.name,
        "src_card_id": src_card.id,
        "src_uid": plan["src_uid"],
        "src_path": src_ep.display(src_path),
        "dest_epic": dest_ep.name,
        "dest_card_id": target_id,
        "dest_uid": plan["dest_uid"],
        "dest_path": dest_ep.display(dest_path),
        "promoted_from": plan["src_uid"],
        "moved_to": None if plan["priv06_split"] else plan["dest_uid"],
        "has_private_companion": bool(plan["priv06_split"]),
        "public_ref": plan["src_uid"] if plan["priv06_split"] else None,
        "stage": clean_stage,
        "gate": plan["gate"],
        "lane": plan["lane"],
        "tags": plan["tags"],
        "visibility": plan["visibility"],
        "title": src_card.title,
        "fast_filed_source": plan["fast_filed_source"],
        "fast_filed_cleared": plan["fast_filed_source"],
        "triage_reminder": _FAST_FILED_TRIAGE_REMINDER if plan["fast_filed_source"] else None,
        "lock_order": [str(e.root.resolve()) for e in lock_epics],
        "rendered": {
            "dest": dest_render_lines,
            "src": src_render_lines,
        },
    }


def _read_epic_status(epic: Any, epic_mod: Any) -> str:
    epic_md = epic.eos / "EPIC.md"
    if not epic_md.is_file():
        return ""
    try:
        fm_text, _body, _n = epic_mod.split_front_matter(epic_md.read_text(encoding="utf-8", errors="replace"))
        meta = cns_config.yaml_safe_load(fm_text or "") or {}
        if isinstance(meta, dict):
            return str(meta.get("status") or "").strip().lower()
    except Exception:
        return ""
    return ""


def _parse_watchlist_stale_refs(
    repo_root: Path,
    *,
    cards_by_uid: dict[str, tuple[Any, Any]],
    cards_by_id: dict[str, list[tuple[Any, Any]]],
    epic_status_by_id: dict[str, str],
    max_hops: int = 5,
) -> list[dict[str, Any]]:
    wl_path = repo_root / "specs" / "WATCHLIST.md"
    if not wl_path.is_file() or wl_path.is_symlink():
        return []
    try:
        lines = wl_path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []

    verdict_col: int | None = None
    item_col = 0
    findings: list[dict[str, Any]] = []

    for lineno, raw in enumerate(lines, 1):
        stripped = raw.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if not cells:
            continue
        if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells):
            continue
        lower_cells = [c.lower() for c in cells]
        if verdict_col is None and "verdict" in lower_cells:
            verdict_col = lower_cells.index("verdict")
            if "item" in lower_cells:
                item_col = lower_cells.index("item")
            continue

        eff_verdict_idx = verdict_col if verdict_col is not None else (3 if len(cells) >= 4 else -1)
        if eff_verdict_idx < 0 or eff_verdict_idx >= len(cells):
            continue
        verdict_clean = re.sub(r"[`*_]+", "", cells[eff_verdict_idx]).strip().lower()
        if verdict_clean != "watch":
            continue

        row_item = re.sub(r"[`*_]+", "", cells[item_col]).strip() if item_col < len(cells) else ""
        ide_refs = sorted(set(_IDE_ID_RE.findall(raw)))
        if not ide_refs:
            continue

        for ide_id in ide_refs:
            candidates = list(cards_by_id.get(ide_id) or [])
            # Prefer EPIC_002_IDE if multiple epics happen to hold an IDE-* card
            candidates.sort(key=lambda pair: (pair[0].name != "EPIC_002_IDE", pair[0].name))
            for src_ep, src_card in candidates:
                if src_card.status != "moved":
                    continue
                cur_ep, cur_card = src_ep, src_card
                hops = 0
                while cur_card.status == "moved" and hops < max_hops:
                    mt = cur_card.opt("moved_to")
                    if not mt or mt not in cards_by_uid:
                        cur_card = None
                        break
                    cur_ep, cur_card = cards_by_uid[mt]
                    hops += 1
                if cur_card is None:
                    continue
                dest_epic_status = epic_status_by_id.get(cur_ep.name, "")
                if cur_card.status == "done" and dest_epic_status == "complete":
                    dest_uid = f"{cur_ep.name}/{cur_card.id}"
                    src_uid = f"{src_ep.name}/{src_card.id}"
                    findings.append({
                        "code": "error_stale_watchlist_reference",
                        "verdict": "error_stale_watchlist_reference",
                        "path": "specs/WATCHLIST.md",
                        "line": lineno,
                        "item": row_item,
                        "ide_id": ide_id,
                        "src_uid": src_uid,
                        "dest_uid": dest_uid,
                        "summary": (
                            f"specs/WATCHLIST.md:{lineno} ({row_item or ide_id}) is still marked 'Watch' "
                            f"while {src_uid} already moved to shipped {dest_uid} (done in complete {cur_ep.name})."
                        ),
                        "recommendation": (
                            f"Update specs/WATCHLIST.md:{lineno} verdict from 'Watch' to 'Adopted' (or remove/archive) "
                            f"citing {dest_uid}."
                        ),
                    })
                    break
    return findings


def _significant_title_tokens(title: str) -> set[str]:
    tokens = {tok for tok in _WORD_RE.findall(str(title or "").lower()) if tok not in _TITLE_STOPWORDS}
    return tokens


def _specific_tags(tags: list[str]) -> set[str]:
    return {t.strip().lower() for t in tags if t and t.strip().lower() not in _GENERIC_TAGS}


def _is_epic_in_private_partition(
    epic: Any,
    *,
    repo_root: Path | None,
    policy: dict[str, Any] | None = None,
    configured_streams: list[dict[str, Any]] | None = None,
) -> bool:
    """Return True if ``epic`` belongs to a private stream or storage root (fail-closed)."""
    try:
        ep_root = Path(epic.root).expanduser().resolve()
        if repo_root is not None:
            resolved_root = Path(repo_root).expanduser().resolve()
            if cns_privacy.is_epic_in_private_stream(
                resolved_root, ep_root, policy=policy, configured_streams=configured_streams
            ):
                return True
            if ep_root.is_relative_to(resolved_root):
                rel_posix = ep_root.relative_to(resolved_root).as_posix().lower()
                if rel_posix.startswith((".cns-local/", ".eos-local/", "internal/private/", "internal/founder-private/")):
                    return True
                return any(part in (".cns-local", ".eos-local", "founder-private") for part in ep_root.relative_to(resolved_root).parts)
            return False
        if cns_privacy.is_epic_meta_private(ep_root):
            return True
        return any(part in (".cns-local", ".eos-local", "founder-private") for part in ep_root.parts)
    except Exception:  # noqa: BLE001 - fail closed on privacy check errors
        return True


def _is_card_in_private_partition(
    ep_is_private: bool,
    card: Any,
    *,
    policy: dict[str, Any] | None = None,
    repo_root: Path | None = None,
) -> bool:
    """Return True if ``card`` belongs to the private partition (fail-closed)."""
    if ep_is_private:
        return True
    try:
        vis = card.opt("visibility")
        if vis and cns_privacy.is_private_visibility(vis, include_repo_private=True):
            return True
        return bool(
            cns_privacy.card_matches_private_policy(
                visibility=vis,
                stream_id=card.opt("stream"),
                tags=card.lst("tags"),
                card_meta=card.meta,
                policy=policy,
                repo_root=repo_root,
            )
        )
    except Exception:  # noqa: BLE001 - fail closed on privacy check errors
        return True


def _scan_overlap_partition(
    *,
    open_deferred: list[tuple[Any, Any, set[str], set[str]]],
    complete_epics: list[Any],
    complete_epic_prose: dict[str, str],
    complete_done_cards: list[tuple[Any, Any, set[str], set[str]]],
    epic_mod: Any,
) -> list[dict[str, Any]]:
    """Run shipped-backlog overlap matching strictly within a single visibility partition."""
    if not open_deferred or (not complete_epics and not complete_done_cards):
        return []

    findings: list[dict[str, Any]] = []
    for dep_ep, d_card, d_tokens, d_tags in open_deferred:
        d_uid = f"{dep_ep.name}/{d_card.id}"
        is_global_backlog_id = bool(_IDE_ID_RE.fullmatch(d_card.id))
        if is_global_backlog_id:
            id_pat = re.compile(
                rf"(?:\b{re.escape(dep_ep.name)}/|(?<![A-Za-z0-9_/-])){re.escape(d_card.id)}(?![A-Za-z0-9_-])"
            )
        else:
            id_pat = re.compile(
                rf"\b{re.escape(dep_ep.name)}/{re.escape(d_card.id)}(?![A-Za-z0-9_-])"
            )
        matched_targets: list[str] = []
        match_reasons: list[str] = []

        # 1. Explicit citation check inside completed epics in the same partition
        for cep in complete_epics:
            if cep.name == dep_ep.name:
                continue
            text = complete_epic_prose.get(cep.name, "")
            for line in text.splitlines():
                if not id_pat.search(line):
                    continue
                if _NEGATED_CITE_CONTEXT_RE.search(line):
                    continue
                matched_targets.append(cep.name)
                cited_label = d_card.id if is_global_backlog_id else d_uid
                match_reasons.append(f"{cep.name} explicitly cites {cited_label}")
                break

        # 2. High-confidence deterministic tag + title-keyword overlap against done cards in the same partition
        for cep, c_card, c_tokens, c_tags in complete_done_cards:
            c_uid = f"{cep.name}/{c_card.id}"
            shared_tokens = d_tokens & c_tokens
            shared_tags = d_tags & c_tags
            union_tokens = d_tokens | c_tokens
            jaccard = (len(shared_tokens) / len(union_tokens)) if union_tokens else 0.0
            min_len = min(len(d_tokens), len(c_tokens))
            overlap_ratio = (len(shared_tokens) / min_len) if min_len else 0.0

            high_tag_and_title = len(shared_tags) >= 2 and len(shared_tokens) >= 2 and jaccard >= 0.25
            high_title_only = len(shared_tokens) >= 4 and overlap_ratio >= 0.45
            if high_tag_and_title or high_title_only:
                matched_targets.append(c_uid)
                detail_bits: list[str] = []
                if shared_tags:
                    detail_bits.append(f"tags={sorted(shared_tags)}")
                if shared_tokens:
                    detail_bits.append(f"keywords={sorted(shared_tokens)[:5]}")
                match_reasons.append(f"{c_uid} ({'; '.join(detail_bits)})")

        if matched_targets:
            unique_targets = list(dict.fromkeys(matched_targets))
            unique_reasons = list(dict.fromkeys(match_reasons))
            first_target = unique_targets[0]
            findings.append({
                "code": "warn_shipped_backlog_overlap",
                "verdict": "warn_shipped_backlog_overlap",
                "path": dep_ep.display(d_card.path),
                "uid": d_uid,
                "card_id": d_card.id,
                "title": d_card.title,
                "matched_targets": unique_targets,
                "reasons": unique_reasons,
                "summary": (
                    f"Open deferred card {d_uid} ({d_card.title!r}) overlaps shipped work in "
                    f"{', '.join(unique_targets[:3])}: {'; '.join(unique_reasons[:2])}."
                ),
                "recommendation": (
                    f"If already shipped, close {d_uid} via "
                    f"`python3 {epic_mod.EPIC_TOOL} status {d_card.id} moved --moved-to {first_target} "
                    f"--epic {dep_ep.display(dep_ep.root)} --note \"Already shipped\"` (or promote/drop)."
                ),
            })

    return findings


def _scan_shipped_backlog_overlap(
    *,
    epics: list[Any],
    cards_by_epic: dict[str, dict[str, Any]],
    epic_status_by_id: dict[str, str],
    epic_mod: Any,
    repo_root: Path | None = None,
    exclude_private: bool = False,
) -> list[dict[str, Any]]:
    """Deterministic, zero-network scan of open deferred cards against completed epics.

    Enforces strict PRIV-01/PRIV-06 partitioning: public deferred cards are matched
    exclusively against public completed epics/cards, and private deferred cards are
    matched exclusively against private completed epics/cards (or skipped when
    ``exclude_private=True``).
    """
    eff_root = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    if eff_root is None and epics:
        eff_root = _infer_repo_root(epics[0], epic_mod)

    policy = cns_privacy.load_privacy_policy(eff_root) if eff_root is not None else None
    configured_streams = cns_privacy._load_all_configured_streams(eff_root) if eff_root is not None else None

    epic_priv_by_root: dict[Path, bool] = {}
    for ep in epics:
        ep_res = Path(ep.root).expanduser().resolve()
        epic_priv_by_root[ep_res] = _is_epic_in_private_partition(
            ep,
            repo_root=eff_root,
            policy=policy,
            configured_streams=configured_streams,
        )

    deferred_epics = [
        ep
        for ep in epics
        if "DEFERRED" in ep.root.parts
        or any(
            not c.error and c.status == "deferred"
            for c in (cards_by_epic.get(ep.name) or {}).values()
        )
    ]
    complete_epics = [ep for ep in epics if epic_status_by_id.get(ep.name) == "complete"]
    if not deferred_epics or not complete_epics:
        return []

    pub_deferred: list[tuple[Any, Any, set[str], set[str]]] = []
    priv_deferred: list[tuple[Any, Any, set[str], set[str]]] = []
    seen_deferred_uids: set[str] = set()
    for dep_ep in deferred_epics:
        dep_is_priv = epic_priv_by_root.get(Path(dep_ep.root).expanduser().resolve(), True)
        for c in (cards_by_epic.get(dep_ep.name) or {}).values():
            if c.error or c.status != "deferred":
                continue
            uid = f"{dep_ep.name}/{c.id}"
            if uid in seen_deferred_uids:
                continue
            seen_deferred_uids.add(uid)
            c_is_priv = _is_card_in_private_partition(
                dep_is_priv,
                c,
                policy=policy,
                repo_root=eff_root,
            )
            entry = (
                dep_ep,
                c,
                _significant_title_tokens(c.title),
                _specific_tags(c.lst("tags")),
            )
            if c_is_priv:
                if not exclude_private:
                    priv_deferred.append(entry)
            else:
                pub_deferred.append(entry)

    if not pub_deferred and not priv_deferred:
        return []

    pub_complete_epics: list[Any] = []
    priv_complete_epics: list[Any] = []
    pub_epic_prose: dict[str, str] = {}
    priv_epic_prose: dict[str, str] = {}
    pub_done_cards: list[tuple[Any, Any, set[str], set[str]]] = []
    priv_done_cards: list[tuple[Any, Any, set[str], set[str]]] = []

    for cep in complete_epics:
        cep_is_priv = epic_priv_by_root.get(Path(cep.root).expanduser().resolve(), True)
        epic_md_text = ""
        epic_md = cep.eos / "EPIC.md"
        if epic_md.is_file():
            try:
                epic_md_text = epic_md.read_text(encoding="utf-8", errors="replace")
            except OSError:
                epic_md_text = ""

        pub_parts: list[str] = [] if cep_is_priv else ([epic_md_text] if epic_md_text else [])
        priv_parts: list[str] = [epic_md_text] if (cep_is_priv and epic_md_text) else []

        for cc in (cards_by_epic.get(cep.name) or {}).values():
            if cc.error or cc.status != "done":
                continue
            cc_is_priv = _is_card_in_private_partition(
                cep_is_priv,
                cc,
                policy=policy,
                repo_root=eff_root,
            )
            card_entry = (
                cep,
                cc,
                _significant_title_tokens(cc.title),
                _specific_tags(cc.lst("tags")),
            )
            card_text_blob = f"{cc.title}\n{cc.body}"
            if cc_is_priv:
                if not exclude_private:
                    priv_parts.append(card_text_blob)
                    priv_done_cards.append(card_entry)
            else:
                pub_parts.append(card_text_blob)
                pub_done_cards.append(card_entry)

        if cep_is_priv:
            if not exclude_private:
                priv_complete_epics.append(cep)
                priv_epic_prose[cep.name] = "\n".join(priv_parts)
        else:
            pub_complete_epics.append(cep)
            pub_epic_prose[cep.name] = "\n".join(pub_parts)
            if priv_parts and not exclude_private:
                priv_complete_epics.append(cep)
                priv_epic_prose[cep.name] = "\n".join(priv_parts)

    findings = _scan_overlap_partition(
        open_deferred=pub_deferred,
        complete_epics=pub_complete_epics,
        complete_epic_prose=pub_epic_prose,
        complete_done_cards=pub_done_cards,
        epic_mod=epic_mod,
    )
    if not exclude_private and priv_deferred:
        findings.extend(
            _scan_overlap_partition(
                open_deferred=priv_deferred,
                complete_epics=priv_complete_epics,
                complete_epic_prose=priv_epic_prose,
                complete_done_cards=priv_done_cards,
                epic_mod=epic_mod,
            )
        )
    return findings


def validate_epic_promotion_links(
    epic: Any,
    cards: dict[str, Any],
    *,
    repo_root: Path | None = None,
    epic_mod: Any | None = None,
) -> tuple[list[str], list[str]]:
    """Validate ``promoted_from`` and bidirectional ``moved_to`` links for ``epic``."""
    em = _resolve_epic_mod(epic_mod)
    eff_root = repo_root if repo_root is not None else _infer_repo_root(epic, em)
    if eff_root is None:
        return [], []

    eff_moved_re = em._effective_moved_to_re(eff_root)
    errors: list[str] = []
    warnings: list[str] = []

    all_epics = _discover_all_epics(eff_root, em)
    epics_by_id = {ep.name: ep for ep in all_epics}
    has_other_epics = any(ep.root.resolve() != epic.root.resolve() for ep in all_epics)

    cards_cache: dict[str, dict[str, Any]] = {epic.name: cards}

    def _load_epic_cards(epic_id: str) -> dict[str, Any] | None:
        if epic_id in cards_cache:
            return cards_cache[epic_id]
        ep_obj = epics_by_id.get(epic_id)
        if ep_obj is None:
            folder = em.find_epic_folder(eff_root, epic_id)
            if folder is not None and ((folder / "_cns" / "work").is_dir() or (folder / "_eos" / "work").is_dir()):
                try:
                    ep_obj = em.load_epic(folder)
                except Exception:
                    ep_obj = None
        if ep_obj is None:
            return None
        loaded, _ = em.load_cards(ep_obj)
        cards_cache[epic_id] = loaded
        return loaded

    for c in cards.values():
        if c.error:
            continue
        uid = f"{epic.name}/{c.id}"
        pf = c.opt("promoted_from")
        if pf:
            m = eff_moved_re.match(pf)
            if not m:
                # Schema validator already reports malformed promoted_from
                continue
            src_epic_id, src_card_id = m.group(1), m.group(2)
            if src_epic_id == epic.name:
                errors.append(f"{c.id}: promoted_from {pf!r} points at this same epic; promotion must cross epics")
                continue
            src_cards = _load_epic_cards(src_epic_id)
            if src_cards is None:
                if has_other_epics or (eff_root / "specs").is_dir():
                    errors.append(
                        f"{c.id}: promoted_from {pf!r} points to missing epic {src_epic_id} (error_mismatched_promotion_link)"
                    )
                else:
                    warnings.append(
                        f"{c.id}: source epic {src_epic_id} for promoted_from {pf!r} not found"
                    )
                continue
            src_card = src_cards.get(src_card_id)
            if src_card is None or src_card.error:
                errors.append(
                    f"{c.id}: promoted_from {pf!r} points to missing/unreadable card {src_card_id} in {src_epic_id} "
                    f"(error_mismatched_promotion_link)"
                )
                continue
            if src_card.status in em.OPEN_STATUSES:
                errors.append(
                    f"{c.id}: promoted_from {pf!r} has unclosed source card {pf} (status={src_card.status!r}; "
                    f"expected status: moved with moved_to: {uid}) (error_unclosed_promoted_source)"
                )
            elif src_card.status != "moved" or src_card.opt("moved_to") != uid:
                errors.append(
                    f"{c.id}: promoted_from {pf!r} disagrees with source card {pf} "
                    f"(status={src_card.status!r}, moved_to={src_card.opt('moved_to')!r}; expected moved_to={uid!r}) "
                    f"(error_mismatched_promotion_link)"
                )

        if c.status == "moved":
            mt = c.opt("moved_to")
            if mt and eff_moved_re.match(mt):
                m_mt = eff_moved_re.match(mt)
                assert m_mt is not None
                dest_epic_id, dest_card_id = m_mt.group(1), m_mt.group(2)
                if dest_epic_id != epic.name:
                    dest_cards = _load_epic_cards(dest_epic_id)
                    if dest_cards is not None and dest_card_id in dest_cards and not dest_cards[dest_card_id].error:
                        dest_card = dest_cards[dest_card_id]
                        dest_pf = dest_card.opt("promoted_from")
                        if dest_pf and dest_pf != uid:
                            errors.append(
                                f"{c.id}: moved_to {mt!r} conflicts with target card promoted_from {dest_pf!r} "
                                f"(expected {uid!r}) (error_mismatched_promotion_link)"
                            )

    return errors, warnings


def audit_backlog_reconciliation(
    repo_root: Path | str,
    *,
    strict: bool = False,
    include_shipped_overlap: bool = True,
    exclude_private: bool = False,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Run full cross-epic backlog promotion & reconciliation audit across ``repo_root``."""
    em = _resolve_epic_mod(epic_mod)
    root = Path(repo_root).expanduser().resolve()
    eff_moved_re = em._effective_moved_to_re(root)
    policy = cns_privacy.load_privacy_policy(root)
    configured_streams = cns_privacy._load_all_configured_streams(root)

    raw_epics = _discover_all_epics(root, em)
    epics: list[Any] = []
    epic_status_by_id: dict[str, str] = {}
    cards_by_epic: dict[str, dict[str, Any]] = {}
    cards_by_uid: dict[str, tuple[Any, Any]] = {}
    cards_by_id: dict[str, list[tuple[Any, Any]]] = {}

    for ep in raw_epics:
        ep_is_priv = _is_epic_in_private_partition(
            ep,
            repo_root=root,
            policy=policy,
            configured_streams=configured_streams,
        )
        if exclude_private and ep_is_priv:
            continue
        epics.append(ep)
        epic_status_by_id[ep.name] = _read_epic_status(ep, em)
        cards, _ = em.load_cards(ep)
        filtered_cards: dict[str, Any] = {}
        for cid, c in cards.items():
            if not c.error and exclude_private and _is_card_in_private_partition(
                ep_is_priv,
                c,
                policy=policy,
                repo_root=root,
            ):
                continue
            filtered_cards[cid] = c
            if c.error:
                continue
            uid = f"{ep.name}/{c.id}"
            cards_by_uid[uid] = (ep, c)
            cards_by_id.setdefault(c.id, []).append((ep, c))
        cards_by_epic[ep.name] = filtered_cards

    hard_errors: list[dict[str, Any]] = []

    for ep in epics:
        for c in (cards_by_epic.get(ep.name) or {}).values():
            if c.error:
                continue
            uid = f"{ep.name}/{c.id}"
            rel_path = ep.display(c.path)

            # 1. Check promoted_from backlinks
            pf = c.opt("promoted_from")
            if pf:
                m_pf = eff_moved_re.match(pf)
                if not m_pf:
                    hard_errors.append({
                        "code": "error_mismatched_promotion_link",
                        "verdict": "error_mismatched_promotion_link",
                        "path": rel_path,
                        "uid": uid,
                        "promoted_from": pf,
                        "summary": f"{uid}: invalid promoted_from {pf!r} (expected '<EPIC_ID>/<CARD_ID>').",
                        "recommendation": f"Fix or remove promoted_from on {uid}.",
                    })
                else:
                    src_epic_id, src_card_id = m_pf.group(1), m_pf.group(2)
                    src_uid = f"{src_epic_id}/{src_card_id}"
                    if src_epic_id == ep.name:
                        hard_errors.append({
                            "code": "error_mismatched_promotion_link",
                            "verdict": "error_mismatched_promotion_link",
                            "path": rel_path,
                            "uid": uid,
                            "src_uid": src_uid,
                            "summary": f"{uid}: promoted_from {pf!r} points to the same epic.",
                            "recommendation": f"Set promoted_from to a distinct source epic card.",
                        })
                    elif src_uid not in cards_by_uid:
                        hard_errors.append({
                            "code": "error_mismatched_promotion_link",
                            "verdict": "error_mismatched_promotion_link",
                            "path": rel_path,
                            "uid": uid,
                            "src_uid": src_uid,
                            "summary": f"{uid}: promoted_from {pf!r} points to missing card {src_uid}.",
                            "recommendation": f"Point promoted_from at an existing source card or remove the broken link.",
                        })
                    else:
                        src_ep, src_card = cards_by_uid[src_uid]
                        src_is_open = src_card.status in em.OPEN_STATUSES
                        src_mt = src_card.opt("moved_to")
                        dest_complete = epic_status_by_id.get(ep.name) == "complete"
                        dest_is_priv_split = (
                            (
                                cns_privacy.is_epic_in_private_stream(root, ep.root)
                                or str(c.opt("visibility") or "").strip().lower() in ("private", "local_private", "repo_private", "tracked")
                            )
                            and src_card.meta.get("has_private_companion") is True
                            and not src_mt
                            and src_card.status in ("done", "dropped")
                        )
                        links_match = (src_card.status == "moved" and src_mt == uid) or dest_is_priv_split
                        verdict = evaluate_backlog_promotion_gate(
                            src_is_open=src_is_open,
                            has_moved_to=bool(src_mt) or dest_is_priv_split,
                            dest_has_promoted_from=True,
                            dest_epic_complete=dest_complete,
                            links_match=links_match,
                            watchlist_stale=False,
                        )
                        if verdict == "error_unclosed_promoted_source":
                            hard_errors.append({
                                "code": verdict,
                                "verdict": verdict,
                                "path": src_ep.display(src_card.path),
                                "uid": src_uid,
                                "src_uid": src_uid,
                                "dest_uid": uid,
                                "summary": (
                                    f"{uid} has promoted_from {pf!r}, but source card {src_uid} is still "
                                    f"status={src_card.status!r} instead of 'moved' -> {uid}."
                                ),
                                "recommendation": (
                                    f"Close {src_uid} via `python3 {em.EPIC_TOOL} status {src_card.id} moved "
                                    f"--moved-to {uid} --epic {src_ep.display(src_ep.root)} "
                                    f"--note \"Promoted to {uid}\"`."
                                ),
                            })
                        elif verdict == "error_mismatched_promotion_link":
                            hard_errors.append({
                                "code": verdict,
                                "verdict": verdict,
                                "path": rel_path,
                                "uid": uid,
                                "src_uid": src_uid,
                                "dest_uid": uid,
                                "summary": (
                                    f"{uid} has promoted_from {pf!r}, but source card {src_uid} has "
                                    f"status={src_card.status!r}, moved_to={src_mt!r} (expected moved_to={uid!r})."
                                ),
                                "recommendation": f"Reconcile moved_to on {src_uid} and promoted_from on {uid}.",
                            })

            # 2. Check moved_to forward links (tolerating pre-S1-04 destination cards without promoted_from)
            mt = c.opt("moved_to")
            if mt:
                m_mt = eff_moved_re.match(mt)
                if not m_mt:
                    hard_errors.append({
                        "code": "error_mismatched_promotion_link",
                        "verdict": "error_mismatched_promotion_link",
                        "path": rel_path,
                        "uid": uid,
                        "moved_to": mt,
                        "summary": f"{uid}: invalid moved_to {mt!r} (expected '<EPIC_ID>/<CARD_ID>').",
                        "recommendation": f"Fix moved_to on {uid}.",
                    })
                else:
                    dest_epic_id, dest_card_id = m_mt.group(1), m_mt.group(2)
                    dest_uid = f"{dest_epic_id}/{dest_card_id}"
                    if dest_epic_id == ep.name:
                        hard_errors.append({
                            "code": "error_mismatched_promotion_link",
                            "verdict": "error_mismatched_promotion_link",
                            "path": rel_path,
                            "uid": uid,
                            "dest_uid": dest_uid,
                            "summary": f"{uid}: moved_to {mt!r} points to the same epic.",
                            "recommendation": f"Point moved_to at a distinct destination epic.",
                        })
                    elif dest_uid not in cards_by_uid:
                        hard_errors.append({
                            "code": "error_mismatched_promotion_link",
                            "verdict": "error_mismatched_promotion_link",
                            "path": rel_path,
                            "uid": uid,
                            "dest_uid": dest_uid,
                            "summary": f"{uid}: moved_to {mt!r} points to missing card {dest_uid}.",
                            "recommendation": f"Fix moved_to on {uid} to reference an existing target card.",
                        })
                    else:
                        if c.status != "moved":
                            hard_errors.append({
                                "code": "error_mismatched_promotion_link",
                                "verdict": "error_mismatched_promotion_link",
                                "path": rel_path,
                                "uid": uid,
                                "dest_uid": dest_uid,
                                "summary": f"{uid}: sets moved_to {mt!r} while status is {c.status!r} (expected 'moved').",
                                "recommendation": f"Set status to 'moved' or remove moved_to on {uid}.",
                            })
                        _dest_ep, dest_card = cards_by_uid[dest_uid]
                        dest_pf = dest_card.opt("promoted_from")
                        if dest_pf and dest_pf != uid:
                            hard_errors.append({
                                "code": "error_mismatched_promotion_link",
                                "verdict": "error_mismatched_promotion_link",
                                "path": rel_path,
                                "uid": uid,
                                "src_uid": uid,
                                "dest_uid": dest_uid,
                                "summary": (
                                    f"{uid} has moved_to {mt!r}, but target {dest_uid} has conflicting "
                                    f"promoted_from {dest_pf!r} (expected {uid!r})."
                                ),
                                "recommendation": f"Align moved_to on {uid} and promoted_from on {dest_uid}.",
                            })

    stale_watchlist = _parse_watchlist_stale_refs(
        root,
        cards_by_uid=cards_by_uid,
        cards_by_id=cards_by_id,
        epic_status_by_id=epic_status_by_id,
        max_hops=getattr(em, "MAX_MOVED_HOPS", 5),
    )

    shipped_overlap = (
        _scan_shipped_backlog_overlap(
            epics=epics,
            cards_by_epic=cards_by_epic,
            epic_status_by_id=epic_status_by_id,
            epic_mod=em,
            repo_root=root,
            exclude_private=exclude_private,
        )
        if include_shipped_overlap
        else []
    )

    errors_out = list(hard_errors)
    warnings_out = list(shipped_overlap)
    if strict:
        errors_out.extend(stale_watchlist)
    else:
        warnings_out.extend(stale_watchlist)

    all_findings = [*hard_errors, *stale_watchlist, *shipped_overlap]
    present_codes = {f["code"] for f in all_findings}
    verdict = "ok"
    for cand_verdict in (
        "error_unclosed_promoted_source",
        "error_mismatched_promotion_link",
        "error_stale_watchlist_reference",
        "warn_shipped_backlog_overlap",
    ):
        if cand_verdict in present_codes:
            verdict = cand_verdict
            break

    return {
        "ok": len(errors_out) == 0,
        "verdict": verdict,
        "strict": bool(strict),
        "epics_scanned": len(epics),
        "cards_scanned": len(cards_by_uid),
        "errors": errors_out,
        "warnings": warnings_out,
        "hard_errors": hard_errors,
        "stale_watchlist": stale_watchlist,
        "shipped_overlap": shipped_overlap,
        "findings": all_findings,
    }


def doctor_backlog_findings(
    repo_root: Path | str,
    *,
    epic_mod: Any | None = None,
) -> list[dict[str, Any]]:
    """Return ``DOC-12`` findings for ``framework/cns_doctor.py``."""
    report = audit_backlog_reconciliation(
        repo_root,
        strict=False,
        include_shipped_overlap=True,
        epic_mod=epic_mod,
    )
    out: list[dict[str, Any]] = []
    for err in report.get("hard_errors") or []:
        out.append({
            "code": "DOC-12",
            "category": str(err.get("code") or "backlog_reconciliation"),
            "severity": "error",
            "path": str(err.get("path") or "specs/"),
            "summary": str(err.get("summary") or ""),
            "recommendation": str(err.get("recommendation") or ""),
            "details": err,
        })
    for wl in report.get("stale_watchlist") or []:
        out.append({
            "code": "DOC-12",
            "category": "error_stale_watchlist_reference",
            "severity": "warning",
            "path": str(wl.get("path") or "specs/WATCHLIST.md"),
            "summary": str(wl.get("summary") or ""),
            "recommendation": str(wl.get("recommendation") or ""),
            "details": wl,
        })
    for ov in report.get("shipped_overlap") or []:
        out.append({
            "code": "DOC-12",
            "category": "warn_shipped_backlog_overlap",
            "severity": "warning",
            "path": str(ov.get("path") or "specs/DEFERRED/"),
            "summary": str(ov.get("summary") or ""),
            "recommendation": str(ov.get("recommendation") or ""),
            "details": ov,
        })
    return out


__all__ = [
    "BACKLOG_PROMOTION_GATE_VERDICTS",
    "audit_backlog_reconciliation",
    "doctor_backlog_findings",
    "evaluate_backlog_promotion_gate",
    "promote_card",
    "validate_epic_promotion_links",
]
