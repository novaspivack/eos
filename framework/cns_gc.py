"""Shipped-Card Closeout & Garbage Collection engine for SwarmCNS (DOC-21, ``cns gc --shipped``).

Pure Python 3.10+ stdlib + sibling SwarmCNS modules (zero network imports,
zero third-party runtime dependencies).

Safety & non-deletion invariant:
- ``scan_shipped_drift(repo_root)`` is strictly read-only.
- ``run_shipped_gc(repo_root, apply=False)`` defaults to ``--dry-run``.
- ``apply=True`` ONLY transitions stale statuses (``done`` / ``complete``) and
  runs epic checkpoints; it NEVER deletes files, cards, or epics.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_config
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_config

try:
    import cns_privacy
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_privacy


CLOSED_CARD_STATUSES: frozenset[str] = frozenset({"done", "moved", "dropped"})
OPEN_CARD_STATUSES: frozenset[str] = frozenset({"todo", "in_progress", "blocked", "deferred"})
_ROADMAP_STAGES: frozenset[str] = frozenset({"IDE", "NOT", "INB", "STR", "RDM"})
_ROADMAP_KINDS: frozenset[str] = frozenset({"idea", "inbox", "roadmap", "strategy", "triage"})
_RELEASE_STAGES: frozenset[str] = frozenset({"REL", "GATE", "S6", "S7"})
_RELEASE_TAGS: frozenset[str] = frozenset({"release", "release-gate", "ship"})
_RELEASE_TITLE_RE = re.compile(
    r"\b(?:release\s+gate|cut\s+release|tag\s+(?:&|and)\s+publish|ship\s+v\d|publish\s+v\d|release\s+v\d)\b",
    re.IGNORECASE,
)
_SEMVER_TAG_RE = re.compile(r"\bv?(\d+\.\d+\.\d+)\b")
_SCAN_SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".cns-site",
        ".cns-board",
        ".cns-chat",
        ".cns-local",
        ".eos-site",
        ".eos-board",
        ".eos-chat",
        ".eos-local",
        "examples",
        "fixtures",
        "test_fixtures",
        "cns",
        "eos",
    }
)


def _et_now() -> datetime:
    try:
        return datetime.now(ZoneInfo("America/New_York"))
    except Exception:
        return datetime.now(timezone.utc)


def _parse_semver_tuple(raw: str | None) -> tuple[int, int, int] | None:
    if not raw:
        return None
    clean = str(raw).strip().lstrip("vV")
    parts = clean.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        return None
    return (int(parts[0]), int(parts[1]), int(parts[2]))


def _extract_highest_semver(texts: list[str]) -> tuple[str, tuple[int, int, int]] | None:
    best_sv: tuple[int, int, int] | None = None
    best_raw = ""
    for txt in texts:
        if not txt:
            continue
        for m in _SEMVER_TAG_RE.finditer(txt):
            sv = _parse_semver_tuple(m.group(1))
            if sv is None:
                continue
            if best_sv is None or sv > best_sv:
                best_sv = sv
                best_raw = f"v{sv[0]}.{sv[1]}.{sv[2]}"
    if best_sv is None:
        return None
    return best_raw, best_sv


def _list_git_tags(root: Path) -> set[str]:
    if not (root / ".git").exists():
        return set()
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "tag", "--list"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()
    tags: set[str] = set()
    for ln in (proc.stdout or "").splitlines():
        t = ln.strip()
        if t:
            tags.add(t)
    return tags


def _tag_matches_git_tags(version_v: str, git_tags: set[str]) -> str | None:
    """Return matching git tag (``vX.Y.Z`` or ``X.Y.Z``) if present in ``git_tags``."""
    bare = version_v.lstrip("vV")
    for cand in (f"v{bare}", bare):
        if cand in git_tags:
            return cand
    return None


def _split_yaml_frontmatter(text: str) -> tuple[dict[str, Any], list[str], int] | None:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end_idx is None:
        return None
    fm_blob = "\n".join(lines[1:end_idx])
    try:
        parsed = cns_config.yaml_safe_load(fm_blob)
    except Exception:
        parsed = None
    if not isinstance(parsed, dict):
        return None
    return parsed, lines, end_idx


def _discover_epic_dirs(root: Path, *, include_private: bool = True) -> list[Path]:
    root_res = root.resolve()
    candidates: list[Path] = []
    seen: set[Path] = set()

    def _walk_dir(start: Path) -> None:
        if not start.is_dir() or start.is_symlink():
            return
        try:
            if not start.resolve().is_relative_to(root_res):
                return
        except OSError:
            return
        for cur_raw, dirnames, filenames in os.walk(start, followlinks=False):
            cur = Path(cur_raw)
            try:
                cur_res = cur.resolve()
                if not cur_res.is_relative_to(root_res):
                    dirnames[:] = []
                    continue
            except OSError:
                dirnames[:] = []
                continue
            if cur != root_res and (cur / ".git").exists():
                dirnames[:] = []
                continue
            if cur.name in ("_cns", "_eos") and "EPIC.md" in filenames:
                ep_dir = cur.parent
                ep_res = ep_dir.resolve()
                if ep_res not in seen:
                    seen.add(ep_res)
                    candidates.append(ep_dir)
                dirnames[:] = []
                continue
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in _SCAN_SKIP_DIRS and not (cur / d).is_symlink()
            )

    specs_dir = root_res / "specs"
    if specs_dir.is_dir() and not specs_dir.is_symlink():
        _walk_dir(specs_dir)

    stream_roots: list[Path] = []
    try:
        cfg = cns_config.load_repo_config(repo_root=root_res)
    except Exception:
        cfg = {}
    for entry in (cfg.get("streams") or []) if isinstance(cfg, dict) else []:
        if isinstance(entry, dict) and entry.get("path"):
            stream_roots.append(root_res / str(entry["path"]))
    if include_private:
        try:
            local_cfg = cns_config.load_local_streams(repo_root=root_res)
        except Exception:
            local_cfg = {}
        for entry in (local_cfg.get("streams") or []) if isinstance(local_cfg, dict) else []:
            if isinstance(entry, dict) and entry.get("path"):
                stream_roots.append(root_res / str(entry["path"]))

    for s_root in stream_roots:
        try:
            if s_root.is_symlink() or not s_root.exists():
                continue
            if not s_root.resolve().is_relative_to(root_res):
                continue
        except OSError:
            continue
        _walk_dir(s_root)

    return sorted(candidates, key=lambda p: p.relative_to(root_res).as_posix())


def _is_standing_stream_epic(
    root: Path,
    ep_dir: Path,
    epic_meta: dict[str, Any],
    cards: list[dict[str, Any]],
) -> bool:
    rel_posix = ep_dir.relative_to(root).as_posix()
    if "/DEFERRED/" in f"/{rel_posix}/" or rel_posix.startswith("specs/DEFERRED/"):
        return True
    if bool(epic_meta.get("standing_stream")) or bool(epic_meta.get("ongoing")):
        return True
    ep_kind = str(epic_meta.get("kind") or epic_meta.get("stream_kind") or "").strip().lower()
    if ep_kind in ("standing_stream", "triage_inbox", "backlog", "ideas", "crm", "watchlist", "notes"):
        return True
    eid = str(epic_meta.get("id") or ep_dir.name).strip().upper()
    if eid.endswith(("_IDE", "_CRM", "_WCH", "_NOT", "_INB")):
        return True
    if cards and all(
        str(c["meta"].get("stage") or "").strip().upper() in cns_config.CORE_LEDGER_STAGES
        for c in cards
    ):
        return True
    return False


def _collect_repo_epics_and_cards(
    root: Path,
    *,
    include_private: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    epics: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    policy = cns_privacy.load_privacy_policy(root)
    for ep_dir in _discover_epic_dirs(root, include_private=include_private):
        is_priv = False
        try:
            is_priv = bool(
                cns_privacy.is_epic_in_private_stream(root, ep_dir)
                or cns_privacy.is_epic_meta_private(ep_dir, repo_root=root, policy=policy)
            )
        except Exception:
            is_priv = False
        if not include_private and is_priv:
            continue

        meta_dir = cns_config.resolve_epic_meta_dir(ep_dir)
        epic_md = meta_dir / "EPIC.md"
        if not epic_md.is_file() or epic_md.is_symlink():
            continue
        try:
            epic_text = epic_md.read_text(encoding="utf-8")
        except OSError:
            continue
        parsed_ep = _split_yaml_frontmatter(epic_text)
        if parsed_ep is None:
            continue
        epic_meta, _, _ = parsed_ep
        eid = str(epic_meta.get("id") or ep_dir.name).strip()
        estatus = str(epic_meta.get("status") or "").strip().lower()

        cards: list[dict[str, Any]] = []
        cards_by_id: dict[str, dict[str, Any]] = {}
        work_dir = meta_dir / "work"
        if work_dir.is_dir() and not work_dir.is_symlink():
            for cf in sorted(work_dir.glob("*.md")):
                if cf.is_symlink() or not cf.is_file():
                    continue
                try:
                    ctext = cf.read_text(encoding="utf-8")
                except OSError:
                    continue
                parsed_c = _split_yaml_frontmatter(ctext)
                if parsed_c is None:
                    continue
                cmeta, _, _ = parsed_c
                c_priv = is_priv
                if not c_priv:
                    try:
                        c_priv = bool(cns_privacy.card_matches_private_policy(card_meta=cmeta, policy=policy, repo_root=root))
                    except Exception:
                        c_priv = False
                if not include_private and c_priv:
                    continue
                cid = str(cmeta.get("id") or cf.stem).strip()
                c_entry = {
                    "id": cid,
                    "path": cf,
                    "rel": cf.relative_to(root).as_posix(),
                    "status": str(cmeta.get("status") or "").strip().lower(),
                    "stage": str(cmeta.get("stage") or "").strip().upper(),
                    "kind": str(cmeta.get("kind") or "").strip().lower(),
                    "meta": cmeta,
                    "is_private": c_priv,
                }
                cards.append(c_entry)
                cards_by_id[cid] = c_entry

        all_closed = bool(cards) and all(c["status"] in CLOSED_CARD_STATUSES for c in cards)
        has_done = any(c["status"] == "done" for c in cards)
        standing = _is_standing_stream_epic(root, ep_dir, epic_meta, cards)
        ep_entry = {
            "id": eid,
            "dir": ep_dir,
            "rel": ep_dir.relative_to(root).as_posix(),
            "epic_md": epic_md,
            "epic_md_rel": epic_md.relative_to(root).as_posix(),
            "status": estatus,
            "meta": epic_meta,
            "cards": cards,
            "cards_by_id": cards_by_id,
            "all_closed": all_closed,
            "has_done": has_done,
            "standing_stream": standing,
            "is_private": is_priv,
        }
        epics.append(ep_entry)
        by_id[eid] = ep_entry
        if ep_dir.name != eid:
            by_id.setdefault(ep_dir.name, ep_entry)
    return epics, by_id


def _is_release_gate_card(card: dict[str, Any]) -> bool:
    meta = card["meta"]
    cid = card["id"].upper()
    stage = card["stage"]
    title = str(meta.get("title") or "")
    raw_tags = meta.get("tags")
    tags = {str(t).strip().lower() for t in raw_tags} if isinstance(raw_tags, (list, tuple, set)) else set()
    gate_val = str(meta.get("gate") or "").strip().lower()
    has_gate = bool(gate_val and gate_val not in ("null", "none", "~", "false"))
    return bool(
        stage in _RELEASE_STAGES
        or (tags & _RELEASE_TAGS)
        or has_gate
        or cid.startswith(("REL-", "GATE-"))
        or _RELEASE_TITLE_RE.search(title)
    )


def _card_target_version_texts(meta: dict[str, Any]) -> list[str]:
    texts: list[str] = []
    for k in ("target_version", "release_tag", "version", "gate"):
        val = meta.get(k)
        if isinstance(val, str) and val.strip():
            texts.append(val.strip())
    wake = meta.get("wake_on")
    if isinstance(wake, dict) and isinstance(wake.get("git_tag"), str):
        texts.append(wake["git_tag"].strip())
    title = meta.get("title")
    if isinstance(title, str) and title.strip():
        texts.append(title.strip())
    return texts


def _resolve_epic_card_ref(ref: str, by_id: dict[str, dict[str, Any]]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    clean = str(ref or "").strip()
    if not clean:
        return None, None
    if "/" in clean:
        ep_part, card_part = clean.split("/", 1)
        ep = by_id.get(ep_part.strip())
        if ep is None:
            return None, None
        return ep, ep["cards_by_id"].get(card_part.strip())
    return by_id.get(clean), None


def _is_epic_completed(ep: dict[str, Any]) -> bool:
    return ep["status"] == "complete" or (not ep["standing_stream"] and ep["all_closed"] and ep["has_done"])


def scan_shipped_drift(
    repo_root: Path | str,
    *,
    include_private: bool = True,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Read-only scan for unclosed shipped epics, release-gate cards, and linked roadmap/strategy/inbox cards."""
    del epic_mod  # reserved for signature parity with other doctor/backlog scanners
    root = Path(repo_root).expanduser().resolve()
    epics, by_id = _collect_repo_epics_and_cards(root, include_private=include_private)
    git_tags = _list_git_tags(root)
    items: list[dict[str, Any]] = []
    cards_scanned = sum(len(ep["cards"]) for ep in epics)

    counts = {
        "completed_epics_still_active": 0,
        "release_gate_cards_open": 0,
        "linked_shipped_cards_open": 0,
    }

    for ep in epics:
        # (a) Completed epics (N/N cards closed with >=1 done, N > 0) still marked status: active
        if not ep["standing_stream"] and ep["status"] == "active" and ep["all_closed"] and ep["has_done"]:
            counts["completed_epics_still_active"] += 1
            items.append(
                {
                    "kind": "completed_epic_active",
                    "epic_id": ep["id"],
                    "epic_rel": ep["rel"],
                    "epic_dir": str(ep["dir"]),
                    "card_id": None,
                    "card_rel": None,
                    "current_status": ep["status"],
                    "target_status": "complete",
                    "matched_ref": f"{len(ep['cards'])}/{len(ep['cards'])} cards closed",
                    "reason": (
                        f"Epic {ep['id']} has {len(ep['cards'])}/{len(ep['cards'])} cards closed "
                        "but EPIC.md is still `status: active`."
                    ),
                    "is_private": ep["is_private"],
                }
            )

        for card in ep["cards"]:
            cstatus = card["status"]
            cmeta = card["meta"]

            # (b) Release-gate cards left in_progress after target version tag shipped in git tags
            if cstatus == "in_progress" and _is_release_gate_card(card):
                best = _extract_highest_semver(_card_target_version_texts(cmeta))
                if best is not None and git_tags:
                    matched_tag = _tag_matches_git_tags(best[0], git_tags)
                    if matched_tag is not None:
                        counts["release_gate_cards_open"] += 1
                        items.append(
                            {
                                "kind": "release_gate_card_open",
                                "epic_id": ep["id"],
                                "epic_rel": ep["rel"],
                                "epic_dir": str(ep["dir"]),
                                "card_id": card["id"],
                                "card_rel": card["rel"],
                                "card_path": str(card["path"]),
                                "current_status": cstatus,
                                "target_status": "done",
                                "matched_ref": matched_tag,
                                "reason": (
                                    f"Release-gate card {ep['id']}/{card['id']} is still `in_progress` "
                                    f"even though git tag `{matched_tag}` has shipped."
                                ),
                                "is_private": card["is_private"],
                            }
                        )
                        continue

            # (c) Linked roadmap / strategy / inbox cards whose target epic is complete or target tag shipped
            if cstatus in OPEN_CARD_STATUSES:
                matched_ref = ""
                reason = ""
                is_roadmap_like = (
                    ep["standing_stream"]
                    or card["stage"] in _ROADMAP_STAGES
                    or card["kind"] in _ROADMAP_KINDS
                    or card["id"].upper().startswith(("INB-", "IDE-", "RDM-", "STR-"))
                )

                # Explicit target_epic / tracks_epic / epic_ref / shipped_in_epic / moved_to / promoted_to
                for field in ("moved_to", "promoted_to", "target_epic", "tracks_epic", "epic_ref", "shipped_in_epic"):
                    raw_val = cmeta.get(field)
                    if not isinstance(raw_val, str) or not raw_val.strip():
                        continue
                    target_ep, target_card = _resolve_epic_card_ref(raw_val, by_id)
                    if target_card is not None and target_card["status"] == "done":
                        matched_ref = raw_val.strip()
                        reason = (
                            f"Linked card {ep['id']}/{card['id']} (`{field}: {matched_ref}`) is still `{cstatus}` "
                            f"even though target card `{matched_ref}` is `done`."
                        )
                        break
                    if target_ep is not None and target_ep["id"] != ep["id"] and _is_epic_completed(target_ep):
                        matched_ref = target_ep["id"]
                        reason = (
                            f"Linked card {ep['id']}/{card['id']} (`{field}: {raw_val.strip()}`) is still `{cstatus}` "
                            f"even though target epic `{matched_ref}` is complete."
                        )
                        break

                # Explicit target_version / release_tag on open linked card
                if not matched_ref and git_tags:
                    ver_texts = [
                        str(cmeta.get(k)).strip()
                        for k in ("target_version", "release_tag")
                        if isinstance(cmeta.get(k), str) and str(cmeta.get(k)).strip()
                    ]
                    if ver_texts:
                        best_ver = _extract_highest_semver(ver_texts)
                        if best_ver is not None:
                            matched_tag = _tag_matches_git_tags(best_ver[0], git_tags)
                            if matched_tag is not None:
                                matched_ref = matched_tag
                                reason = (
                                    f"Linked card {ep['id']}/{card['id']} targets `{matched_tag}`, "
                                    f"which has shipped in git tags, but card is still `{cstatus}`."
                                )

                # PRIV-06 public_ref on roadmap / strategy / inbox / idea cards
                if not matched_ref and is_roadmap_like:
                    pub_ref = cmeta.get("public_ref")
                    if isinstance(pub_ref, str) and pub_ref.strip():
                        target_ep, target_card = _resolve_epic_card_ref(pub_ref, by_id)
                        if target_card is not None and target_card["status"] == "done":
                            matched_ref = pub_ref.strip()
                            reason = (
                                f"Roadmap/strategy/inbox card {ep['id']}/{card['id']} (`public_ref: {matched_ref}`) "
                                f"is still `{cstatus}` after `{matched_ref}` became `done`."
                            )
                        elif target_ep is not None and _is_epic_completed(target_ep):
                            matched_ref = target_ep["id"]
                            reason = (
                                f"Roadmap/strategy/inbox card {ep['id']}/{card['id']} (`public_ref: {pub_ref.strip()}`) "
                                f"is still `{cstatus}` after target epic `{matched_ref}` completed."
                            )

                if matched_ref:
                    counts["linked_shipped_cards_open"] += 1
                    items.append(
                        {
                            "kind": "linked_shipped_card_open",
                            "epic_id": ep["id"],
                            "epic_rel": ep["rel"],
                            "epic_dir": str(ep["dir"]),
                            "card_id": card["id"],
                            "card_rel": card["rel"],
                            "card_path": str(card["path"]),
                            "current_status": cstatus,
                            "target_status": "done",
                            "matched_ref": matched_ref,
                            "reason": reason,
                            "is_private": card["is_private"],
                        }
                    )

    total = len(items)
    counts["total"] = total
    return {
        "ok": True,
        "clean": total == 0,
        "repo_root": str(root),
        "epics_scanned": len(epics),
        "cards_scanned": cards_scanned,
        "git_tags_count": len(git_tags),
        "counts": counts,
        "items": items,
    }


def _update_frontmatter_key(text: str, key: str, new_value: str) -> tuple[str, bool]:
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return text, False
    end_idx = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end_idx is None:
        return text, False
    pat = re.compile(rf"^({re.escape(key)}\s*:).*$")
    for idx in range(1, end_idx):
        m = pat.match(lines[idx])
        if m:
            replacement = f"{m.group(1)} {new_value}"
            if lines[idx] == replacement:
                return text, False
            lines[idx] = replacement
            return "\n".join(lines), True
    return text, False


def _append_history_line(text: str, entry: str) -> str:
    lines = text.split("\n")
    hist_idx = next((i for i, ln in enumerate(lines) if ln.strip() == "## History"), None)
    if hist_idx is None:
        suffix = "" if text.endswith("\n") else "\n"
        return f"{text}{suffix}\n## History\n\n{entry}\n"
    insert_at = hist_idx + 1
    while insert_at < len(lines) and not lines[insert_at].startswith("## "):
        insert_at += 1
    while insert_at > hist_idx + 1 and lines[insert_at - 1].strip() == "":
        insert_at -= 1
    if insert_at == hist_idx + 1:
        lines.insert(insert_at, "")
        insert_at += 1
    lines.insert(insert_at, entry)
    return "\n".join(lines)


def _close_card_on_disk(card_path: Path, *, old_status: str, reason: str) -> bool:
    text = card_path.read_text(encoding="utf-8")
    stamp = _et_now()
    today_s = stamp.strftime("%Y-%m-%d")
    ts_s = stamp.strftime("%Y-%m-%d %H:%M ET")

    updated_text, changed_status = _update_frontmatter_key(text, "status", "done")
    if not changed_status and old_status == "done":
        return False
    updated_text, _ = _update_frontmatter_key(updated_text, "updated", f'"{today_s}"')
    for clear_key in ("awaiting", "agent", "claimed_at", "claimed_session_id", "owner_pid"):
        if clear_key == "agent" and old_status != "in_progress":
            continue
        updated_text, _ = _update_frontmatter_key(updated_text, clear_key, "null")
    hist_line = f"- {ts_s} — status {old_status} -> done (cns gc --shipped): {reason}"
    updated_text = _append_history_line(updated_text, hist_line)
    atomic_write_text(card_path, updated_text)
    return True


def _close_epic_on_disk(epic_md: Path) -> bool:
    text = epic_md.read_text(encoding="utf-8")
    updated_text, changed = _update_frontmatter_key(text, "status", "complete")
    if not changed:
        return False
    atomic_write_text(epic_md, updated_text)
    return True


def _resolve_epic_mod(epic_mod: Any | None = None) -> Any | None:
    if epic_mod is not None:
        return epic_mod
    try:
        import epic as _ep  # type: ignore[import-not-found]
        return _ep
    except ImportError:
        try:
            from . import epic as _ep  # type: ignore[no-redef]
            return _ep
        except ImportError:
            return None


def _checkpoint_epic_dir(epic_dir: Path, em: Any | None) -> str:
    if em is None:
        return "skipped_no_epic_mod"
    try:
        ep = em.load_epic(epic_dir)
        code, _lines = em.run_checkpoint(ep)
        if code == 0:
            return "checkpointed"
        em.render_epic(ep)
        return "rendered_validation_warn"
    except Exception:
        return "checkpoint_error"


def run_shipped_gc(
    repo_root: Path | str,
    *,
    apply: bool = False,
    include_private: bool = True,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Detect (and optionally close/checkpoint) shipped cards & completed epics with ZERO deletions."""
    root = Path(repo_root).expanduser().resolve()
    scan = scan_shipped_drift(root, include_private=include_private, epic_mod=epic_mod)
    if not apply:
        return {
            **scan,
            "mode": "dry_run",
            "applied": [],
            "checkpointed_epics": [],
            "deleted_files": [],
        }

    em = _resolve_epic_mod(epic_mod)
    applied: list[dict[str, Any]] = []
    touched_epics: dict[str, Path] = {}

    # 1. Close stale open cards (release-gate & linked shipped cards) first
    for item in scan["items"]:
        if item["kind"] not in ("release_gate_card_open", "linked_shipped_card_open"):
            continue
        card_path = Path(item["card_path"])
        if card_path.is_symlink() or not card_path.is_file():
            continue
        if _close_card_on_disk(card_path, old_status=item["current_status"], reason=item["reason"]):
            applied.append(
                {
                    "kind": item["kind"],
                    "epic_id": item["epic_id"],
                    "card_id": item["card_id"],
                    "from_status": item["current_status"],
                    "to_status": "done",
                    "matched_ref": item["matched_ref"],
                }
            )
            touched_epics[item["epic_id"]] = Path(item["epic_dir"])

    # 2. Close completed epics (re-scan after card closures so epics whose last card just closed are caught too)
    post_card_scan = scan_shipped_drift(root, include_private=include_private, epic_mod=em)
    for item in post_card_scan["items"]:
        if item["kind"] != "completed_epic_active":
            continue
        ep_dir = Path(item["epic_dir"])
        meta_dir = cns_config.resolve_epic_meta_dir(ep_dir)
        epic_md = meta_dir / "EPIC.md"
        if epic_md.is_symlink() or not epic_md.is_file():
            continue
        if _close_epic_on_disk(epic_md):
            applied.append(
                {
                    "kind": "completed_epic_active",
                    "epic_id": item["epic_id"],
                    "card_id": None,
                    "from_status": "active",
                    "to_status": "complete",
                    "matched_ref": item["matched_ref"],
                }
            )
            touched_epics[item["epic_id"]] = ep_dir

    # 3. Checkpoint every touched epic
    checkpointed_epics: list[dict[str, str]] = []
    for eid in sorted(touched_epics):
        ep_dir = touched_epics[eid]
        cp_status = _checkpoint_epic_dir(ep_dir, em)
        checkpointed_epics.append({"epic_id": eid, "status": cp_status})

    final_scan = scan_shipped_drift(root, include_private=include_private, epic_mod=em)
    return {
        **final_scan,
        "mode": "apply",
        "initial_drift_count": scan["counts"]["total"],
        "applied_count": len(applied),
        "applied": applied,
        "checkpointed_epics": checkpointed_epics,
        "deleted_files": [],
    }


def format_gc_report(report: dict[str, Any]) -> str:
    """Format a concise human- and agent-readable summary for ``cns gc --shipped``."""
    mode = str(report.get("mode") or "dry_run")
    counts = report.get("counts") or {}
    lines = [
        f"SwarmCNS GC ({mode}) — {report.get('repo_root', '')}",
        (
            f"Scanned {report.get('epics_scanned', 0)} epic(s), "
            f"{report.get('cards_scanned', 0)} card(s), "
            f"{report.get('git_tags_count', 0)} git tag(s)."
        ),
    ]
    if report.get("applied"):
        lines.append("")
        lines.append(f"Closed {len(report['applied'])} item(s) (0 files deleted):")
        for act in report["applied"]:
            target = f"{act['epic_id']}/{act['card_id']}" if act.get("card_id") else act["epic_id"]
            lines.append(
                f"  [CLOSED] {target}: {act['from_status']} -> {act['to_status']} ({act['matched_ref']})"
            )
    if report.get("checkpointed_epics"):
        lines.append("Checkpointed epics: " + ", ".join(f"{e['epic_id']} ({e['status']})" for e in report["checkpointed_epics"]))

    remaining = report.get("items") or []
    if not remaining:
        lines.append("")
        lines.append("OK: zero unclosed shipped epics or cards detected.")
    else:
        lines.append("")
        lines.append(
            f"Found {counts.get('total', len(remaining))} unclosed shipped item(s) "
            f"(epics={counts.get('completed_epics_still_active', 0)}, "
            f"release_gates={counts.get('release_gate_cards_open', 0)}, "
            f"linked={counts.get('linked_shipped_cards_open', 0)}):"
        )
        for it in remaining:
            target = f"{it['epic_id']}/{it['card_id']}" if it.get("card_id") else it["epic_id"]
            lines.append(f"  [{it['kind']}] {target} -> {it['target_status']}: {it['reason']}")
        if mode == "dry_run":
            lines.append("")
            lines.append("Run with `--apply` (e.g. `cns gc --shipped --apply`) to close and checkpoint cleanly (zero deletions).")
    return "\n".join(lines)


def register_gc_subparser(subparsers: Any) -> Any:
    """Register the ``gc`` subcommand on an argparse subparsers object."""
    gc_p = subparsers.add_parser(
        "gc",
        help="detect and close unclosed shipped epics, release-gate cards, and linked shipped cards (never deletes files)",
    )
    gc_p.add_argument("--repo", type=Path, default=None, help="repository root (defaults to owning repo or cwd)")
    gc_p.add_argument("--shipped", action="store_true", help="audit/close unclosed shipped epics and cards")
    gc_p.add_argument("--dry-run", dest="dry_run", action="store_true", help="preview shipped closeout candidates without writing (default)")
    gc_p.add_argument("--apply", action="store_true", help="close detected shipped cards/epics and checkpoint affected epics (never deletes files)")
    gc_p.add_argument("--exclude-private", dest="exclude_private", action="store_true", help="skip private streams/cards")
    gc_p.add_argument("--strict", action="store_true", help="exit 1 if unclosed shipped drift remains")
    gc_p.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    return gc_p


def cmd_gc(args: Any, *, epic_mod: Any | None = None) -> int:
    """CLI handler for ``cns gc --shipped [--dry-run | --apply] [--json] [--strict]``."""
    raw_repo = getattr(args, "repo", None)
    em = _resolve_epic_mod(epic_mod)
    if raw_repo is not None:
        repo_root = Path(raw_repo).expanduser().resolve()
    elif em is not None and hasattr(em, "_resolve_cli_repo_root"):
        repo_root = em._resolve_cli_repo_root(None)
    else:
        repo_root = Path.cwd().resolve()

    apply = bool(getattr(args, "apply", False)) and not bool(getattr(args, "dry_run", False))
    include_private = not bool(getattr(args, "exclude_private", False))
    report = run_shipped_gc(
        repo_root,
        apply=apply,
        include_private=include_private,
        epic_mod=em,
    )
    if apply:
        try:
            import cns_housekeep as _cns_hk  # noqa: PLC0415
        except ImportError:  # pragma: no cover - package-relative fallback
            from . import cns_housekeep as _cns_hk  # noqa: PLC0415
        try:
            _cns_hk.maybe_run_trigger(
                repo_root,
                trigger="post_gc",
                apply=True,
                exclude_private=not include_private,
            )
        except Exception as exc:  # noqa: BLE001
            report["housekeep_warning"] = str(exc)
    if bool(getattr(args, "as_json", False)):
        print(json.dumps(report, indent=2))
    else:
        print(format_gc_report(report))
    if bool(getattr(args, "strict", False)) and not report["clean"]:
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    register_gc_subparser(sub)
    args = ap.parse_args(["gc", *(argv or [])] if not (argv and argv[0] == "gc") else argv)
    return cmd_gc(args)


__all__ = [
    "CLOSED_CARD_STATUSES",
    "OPEN_CARD_STATUSES",
    "cmd_gc",
    "format_gc_report",
    "main",
    "register_gc_subparser",
    "run_shipped_gc",
    "scan_shipped_drift",
]
