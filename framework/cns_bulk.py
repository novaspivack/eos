"""Safe, dry-run-by-default bulk card operations engine for EOS (v1.10.0).

Pure Python 3.9+ stdlib + sibling EOS modules (``_atomic``, ``cns_backlog``,
``cns_config``, ``cns_privacy``, ``epic``). Zero network imports, zero
``framework -> modules`` imports, zero ``shell=True``, zero nested locks, and
ZERO delete/trash capability.

Hard safety guardrails (fail-closed):
  - Dry-run by default (``apply=False``): previews matched cards, per-card
    planned diffs, and touched epics with zero disk writes.
  - Strict ``PRIV-06`` isolation: skips private streams/cards by default
    (``include_private=False``) and runs ``cns_privacy.check_priv06_references()``
    plus ``cns_privacy.enforce_card_write_privacy()`` BEFORE writing any public
    card.
  - Refuses unsafe status bypasses: ``set_status="done"`` and
    ``set_status="moved"`` raise ``ValueError``.
  - Active-claim protection: cards where ``epic.is_card_claimed(card)`` is True
    are skipped into ``skipped_claimed`` and never clobbered.
  - Append-only ``## History`` & immutable provenance: ``replace_text`` updates
    title and non-History body sections ONLY — never mutates ``## History``,
    ``id``, ``created``, ``evidence``, or ``evidence_hashes``. Every modified
    card receives a single timestamped audit line in ``## History``.
  - Atomic write + ``epic.render_epic()`` + ``epic.validate(ep, strict=True)``
    with snapshot rollback on error.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
from typing import Any, Sequence

try:
    from _atomic import atomic_write_text
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_text

try:
    import cns_backlog
except ImportError:  # pragma: no cover - package-relative fallback
    from . import cns_backlog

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


_HEADING_RE = re.compile(r"^##\s+(.+?)\s*#*\s*$")
_PERSONA_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_AC_FORMAT_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
_DISALLOWED_BULK_STATUSES: frozenset[str] = frozenset({"done", "moved", "in_progress"})
_IMMUTABLE_KEYS: frozenset[str] = frozenset({"id", "created", "evidence", "evidence_hashes"})
_REQUIRED_NULLABLE_KEYS: frozenset[str] = frozenset({"owner", "lane", "gate"})


def _resolve_epic_mod(epic_mod: Any | None = None) -> Any:
    return cns_backlog._resolve_epic_mod(epic_mod)


def _normalize_filter_set(
    raw: Sequence[str] | str | None,
    *,
    lower: bool = False,
    upper: bool = False,
) -> set[str] | None:
    if raw is None:
        return None
    items = [raw] if isinstance(raw, str) else list(raw)
    out: set[str] = set()
    for item in items:
        s = str(item or "").strip()
        if not s:
            continue
        if lower:
            s = s.lower()
        elif upper:
            s = s.upper()
        out.add(s)
    return out or None


def _normalize_str_list(raw: Sequence[str] | str | None) -> list[str]:
    if raw is None:
        return []
    items = [raw] if isinstance(raw, str) else list(raw)
    out: list[str] = []
    for item in items:
        s = str(item or "").strip()
        if not s:
            continue
        if "\x00" in s or "\n" in s or "\r" in s:
            raise ValueError(f"Invalid control character in value {item!r}")
        if s not in out:
            out.append(s)
    return out


def _parse_replacement_pairs(
    raw: Sequence[str | tuple[str, str]],
    *,
    param_name: str,
) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for item in raw:
        if isinstance(item, tuple):
            if len(item) != 2:
                raise ValueError(f"{param_name} tuple must have 2 elements, got {item!r}")
            old_s, new_s = str(item[0]), str(item[1])
        elif isinstance(item, str):
            if "=" not in item:
                raise ValueError(f"{param_name} entry {item!r} must have 'old=new' format")
            old_s, new_s = item.split("=", 1)
        else:
            raise ValueError(f"{param_name} entry must be 'old=new' string or (old, new) tuple")
        if not old_s:
            raise ValueError(f"{param_name} 'old' string must not be empty")
        if "\x00" in old_s or "\x00" in new_s:
            raise ValueError(f"{param_name} must not contain NUL bytes")
        pairs.append((old_s, new_s))
    return pairs


def _sanitize_history_note(text: str) -> str:
    clean = " ".join(str(text or "").replace("\x00", "").splitlines()).strip()
    if len(clean) > 200:
        clean = clean[:197].rstrip() + "..."
    return clean


def _assert_no_symlink_components(
    root: Path,
    target: Path,
    *,
    em: Any,
    raw_label: str,
) -> None:
    """Verify ``target`` and every unresolved ancestor under ``root`` are symlink-free."""
    if os.path.islink(str(target)) or target.is_symlink():
        raise em.PathContainmentError(f"Refusing symlinked epic path {raw_label!r}")
    try:
        rel_parts = target.relative_to(root).parts
        cur = root
        for part in rel_parts:
            cur = cur / part
            if os.path.islink(str(cur)) or cur.is_symlink():
                raise em.PathContainmentError(f"Refusing symlinked directory component {cur} in {raw_label!r}")
    except ValueError:
        # Check parent segments directly if target was not lexically relative to root
        for parent in (target, *target.parents):
            if parent == root or parent == parent.parent:
                break
            if os.path.islink(str(parent)) or parent.is_symlink():
                raise em.PathContainmentError(f"Refusing symlinked directory component {parent} in {raw_label!r}")
    for meta_name in ("_cns", "_eos"):
        for sub in (target / meta_name, target / meta_name / "EPIC.md", target / meta_name / "work"):
            if os.path.islink(str(sub)) or sub.is_symlink():
                raise em.PathContainmentError(f"Refusing symlinked SwarmCNS metadata path {sub}")


def _resolve_target_epics(
    root: Path,
    em: Any,
    *,
    epic_paths: Sequence[Path | str] | Path | str | None,
    all_epics: bool,
    include_private: bool,
    policy: dict[str, Any],
    configured_streams: list[dict[str, Any]],
) -> list[Any]:
    epics: list[Any] = []
    seen_roots: set[Path] = set()

    if epic_paths is not None:
        raw_list = (
            [epic_paths]
            if isinstance(epic_paths, (str, Path))
            else list(epic_paths)
        )
        if not raw_list and not all_epics:
            raise ValueError("epic_paths must not be empty unless all_epics=True")
        for raw_ep in raw_list:
            ep_str = str(raw_ep).strip()
            if not ep_str or "\x00" in ep_str:
                raise ValueError(f"Invalid epic path {raw_ep!r}")
            cand = Path(ep_str).expanduser()
            raw_target = cand if cand.is_absolute() else (root / cand)
            _assert_no_symlink_components(root, raw_target, em=em, raw_label=ep_str)
            resolved = raw_target.resolve()
            if not resolved.is_relative_to(root):
                raise em.PathContainmentError(
                    f"Epic path {raw_ep!r} resolves outside repository root {root}"
                )
            ep_obj = cns_backlog._resolve_epic_arg(root, ep_str, em)
            ep_raw_root = Path(ep_obj.root).expanduser()
            _assert_no_symlink_components(root, ep_raw_root, em=em, raw_label=ep_str)
            if os.path.islink(str(ep_obj.eos)) or ep_obj.eos.is_symlink() or os.path.islink(str(ep_obj.work)) or ep_obj.work.is_symlink():
                raise em.PathContainmentError(f"Refusing symlinked epic directory {ep_obj.root}")
            ep_res = ep_raw_root.resolve()
            if ep_res not in seen_roots:
                seen_roots.add(ep_res)
                epics.append(ep_obj)

    if all_epics:
        for ep_obj in cns_backlog._discover_all_epics(root, em):
            ep_raw_root = Path(ep_obj.root).expanduser()
            if (
                os.path.islink(str(ep_raw_root))
                or ep_raw_root.is_symlink()
                or os.path.islink(str(ep_obj.eos))
                or ep_obj.eos.is_symlink()
                or os.path.islink(str(ep_obj.work))
                or ep_obj.work.is_symlink()
            ):
                continue
            ep_res = ep_raw_root.resolve()
            if ep_res not in seen_roots:
                seen_roots.add(ep_res)
                epics.append(ep_obj)
        if include_private:
            for ep_dir in cns_privacy._discover_epic_dirs_for_privacy(root, configured_streams, policy):
                if os.path.islink(str(ep_dir)) or ep_dir.is_symlink():
                    continue
                ep_res = ep_dir.resolve()
                if ep_res in seen_roots:
                    continue
                if not any((ep_res / m / "EPIC.md").is_file() and (ep_res / m / "work").is_dir() for m in ("_cns", "_eos")):
                    continue
                try:
                    ep_obj = em.load_epic(ep_res)
                except Exception:  # noqa: BLE001 - skip invalid private dir
                    continue
                seen_roots.add(ep_res)
                epics.append(ep_obj)

    if epic_paths is None and not all_epics:
        if any((root / m / "EPIC.md").is_file() and (root / m / "work").is_dir() for m in ("_cns", "_eos")):
            _assert_no_symlink_components(root, root, em=em, raw_label=str(root))
            ep_obj = em.load_epic(root)
            epics.append(ep_obj)
        else:
            raise ValueError("Specify epic_paths or all_epics=True")

    return sorted(epics, key=lambda e: (str(Path(e.root).expanduser().resolve()), e.name))


def _non_history_body_text(body: str) -> str:
    """Return all body text excluding ``## History`` for ``match_text`` filtering."""
    kept: list[str] = []
    in_history = False
    for line in str(body or "").splitlines():
        m = _HEADING_RE.match(line)
        if m:
            in_history = m.group(1).strip().lower() == "history"
            if not in_history:
                kept.append(line)
            continue
        if not in_history:
            kept.append(line)
    return "\n".join(kept)


def _card_matches_filters(
    card: Any,
    *,
    ids_set: set[str] | None,
    status_set: set[str] | None,
    stage_set: set[str] | None,
    tag_set: set[str] | None,
    lane_set: set[str] | None,
    owner_set: set[str] | None,
    persona_set: set[str] | None,
    match_text_low: str | None,
) -> bool:
    if ids_set is not None and card.id not in ids_set:
        return False
    if status_set is not None and card.status.strip().lower() not in status_set:
        return False
    if stage_set is not None and card.stage.strip().upper() not in stage_set:
        return False
    if tag_set is not None:
        card_tags_low = {t.strip().lower() for t in card.lst("tags")}
        if not (card_tags_low & tag_set):
            return False
    if lane_set is not None:
        lane_val = (card.opt("lane") or "").strip().lower()
        if lane_val not in lane_set:
            return False
    if owner_set is not None:
        owner_val = (card.opt("owner") or "").strip().lower()
        if owner_val not in owner_set:
            return False
    if persona_set is not None:
        persona_val = (card.opt("persona") or "").strip().lower()
        if persona_val not in persona_set:
            return False
    if match_text_low:
        haystack = "\n".join([
            card.title,
            " ".join(card.lst("tags")),
            _non_history_body_text(card.body),
        ]).lower()
        if match_text_low not in haystack:
            return False
    return True


def _apply_replace_text_rules(text: str, rules: list[tuple[str, str]]) -> str:
    out = text
    for old_s, new_s in rules:
        if old_s in out:
            out = out.replace(old_s, new_s)
    return out


def _rewrite_body_preserving_history(
    body: str,
    *,
    card_id: str,
    old_title: str,
    new_title: str,
    replace_rules: list[tuple[str, str]],
) -> tuple[str, bool]:
    """Update title heading + non-History body sections without touching ``## History``."""
    if not replace_rules and new_title == old_title:
        return body, False

    had_trailing_nl = body.endswith("\n")
    lines = body.splitlines()
    title_heading_re = re.compile(rf"^(#\s+{re.escape(card_id)}\s+[—–-]\s+)(.+)$")

    segments: list[tuple[str | None, list[str]]] = []
    cur_sec: str | None = None
    cur_lines: list[str] = []
    for line in lines:
        m = _HEADING_RE.match(line)
        if m:
            segments.append((cur_sec, cur_lines))
            cur_sec = m.group(1).strip()
            cur_lines = [line]
        else:
            cur_lines.append(line)
    segments.append((cur_sec, cur_lines))

    rebuilt_lines: list[str] = []
    for sec_name, sec_lines in segments:
        if sec_name is None:
            # Preamble before first ## heading: sync # <ID> — <title> and apply rules to non-heading lines
            for ln in sec_lines:
                hm = title_heading_re.match(ln)
                if hm and new_title != old_title:
                    rebuilt_lines.append(f"{hm.group(1)}{new_title}")
                elif hm and replace_rules:
                    rebuilt_lines.append(f"{hm.group(1)}{_apply_replace_text_rules(hm.group(2), replace_rules)}")
                elif replace_rules and not ln.lstrip().startswith("#"):
                    rebuilt_lines.append(_apply_replace_text_rules(ln, replace_rules))
                else:
                    rebuilt_lines.append(ln)
        elif sec_name.lower() == "history":
            # Append-only invariant: existing ## History is NEVER modified by replace_text
            rebuilt_lines.extend(sec_lines)
        else:
            header_line = sec_lines[0]
            content_blob = "\n".join(sec_lines[1:])
            updated_blob = _apply_replace_text_rules(content_blob, replace_rules) if replace_rules else content_blob
            rebuilt_lines.append(header_line)
            if sec_lines[1:]:
                rebuilt_lines.extend(updated_blob.split("\n"))

    new_body = "\n".join(rebuilt_lines)
    if had_trailing_nl and not new_body.endswith("\n"):
        new_body += "\n"
    return new_body, new_body != body


def _append_history_line(body: str, entry: str) -> str:
    """Append a single timestamped audit entry to ``## History``."""
    had_trailing_nl = body.endswith("\n")
    lines = body.splitlines()
    hist_idx = next(
        (i for i, ln in enumerate(lines) if re.match(r"^##\s+History\s*$", ln, re.IGNORECASE)),
        None,
    )
    if hist_idx is None:
        while lines and not lines[-1].strip():
            lines.pop()
        lines.extend(["", "## History", "", entry])
    else:
        end_idx = next(
            (i for i in range(hist_idx + 1, len(lines)) if re.match(r"^#{1,2}\s", lines[i])),
            len(lines),
        )
        last = end_idx - 1
        while last > hist_idx and not lines[last].strip():
            last -= 1
        insert_at = last + 1
        if last > hist_idx:
            lines[insert_at:insert_at] = [entry]
        else:
            lines[insert_at:insert_at] = ["", entry]
    out = "\n".join(lines)
    if had_trailing_nl or not out.endswith("\n"):
        out += "\n"
    return out


def _rewrite_front_matter_lines(
    fm_lines: list[str],
    updates: dict[str, Any],
    *,
    em: Any,
) -> list[str]:
    """Update front-matter lines in-place, preserving formatting of untouched keys."""
    out: list[str] = []
    remaining = dict(updates)
    i = 0
    n = len(fm_lines)
    key_pat = re.compile(r"^([A-Za-z0-9_]+)\s*:(.*)$")

    while i < n:
        line = fm_lines[i]
        m = key_pat.match(line)
        if m and m.group(1) in remaining:
            key = m.group(1)
            val = remaining.pop(key)
            # Consume any multi-line indented continuation belonging to this key
            j = i + 1
            while j < n and (fm_lines[j].startswith(" ") or fm_lines[j].startswith("\t")):
                j += 1
            if val is None and key not in _REQUIRED_NULLABLE_KEYS:
                i = j
                continue
            rendered = f"{key}: {em._format_fm_value(val)}"
            out.append(rendered)
            i = j
            continue
        out.append(line)
        i += 1

    # Insert any newly added keys right before `updated:` (or at end of front matter)
    if remaining:
        updated_idx = next((idx for idx, ln in enumerate(out) if ln.startswith("updated:")), len(out))
        inserts: list[str] = []
        for k, v in remaining.items():
            if k in _IMMUTABLE_KEYS:
                continue
            if v is None and k not in _REQUIRED_NULLABLE_KEYS:
                continue
            inserts.append(f"{k}: {em._format_fm_value(v)}")
        out[updated_idx:updated_idx] = inserts

    return out


def _plan_card_mutation(
    card: Any,
    epic: Any,
    *,
    root: Path,
    em: Any,
    eff_stages: tuple[str, ...],
    add_tags: list[str],
    remove_tags: list[str],
    replace_tags: list[tuple[str, str]],
    set_status: str | None,
    set_owner: str | None,
    set_lane: str | None,
    set_stage: str | None,
    set_priority: int | None,
    set_persona: str | None,
    set_ac_format: str | None,
    add_related: list[str],
    remove_related: list[str],
    add_decisions: list[str],
    replace_text_rules: list[tuple[str, str]],
    note: str,
    stamp_str: str,
    today_str: str,
    force: bool = False,
    repo_cfg: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Compute planned front-matter + body changes for a single card without writing."""
    updates: dict[str, Any] = {}
    diff_summary: dict[str, dict[str, Any]] = {}
    summary_bits: list[str] = []

    # 1. Tags mutations
    old_tags = list(card.lst("tags"))
    new_tags = list(old_tags)
    if replace_tags:
        replaced_tags: list[str] = []
        for t in new_tags:
            cur = t
            for old_t, new_t in replace_tags:
                if cur == old_t:
                    cur = new_t
            if cur and cur not in replaced_tags:
                replaced_tags.append(cur)
        new_tags = replaced_tags
    if remove_tags:
        rm_set = set(remove_tags)
        new_tags = [t for t in new_tags if t not in rm_set]
    if add_tags:
        for t in add_tags:
            if t not in new_tags:
                new_tags.append(t)
    if new_tags != old_tags:
        updates["tags"] = new_tags
        diff_summary["tags"] = {"old": old_tags, "new": new_tags}
        summary_bits.append(f"tags({len(old_tags)}->{len(new_tags)})")

    # 2. Related mutations
    old_related = list(card.lst("related"))
    new_related = list(old_related)
    if remove_related:
        rm_rel = set(remove_related)
        new_related = [r for r in new_related if r not in rm_rel]
    if add_related:
        for r in add_related:
            if r not in new_related:
                new_related.append(r)
    if new_related != old_related:
        updates["related"] = new_related
        diff_summary["related"] = {"old": old_related, "new": new_related}
        summary_bits.append(f"related({len(old_related)}->{len(new_related)})")

    # 3. Decisions mutations
    old_decisions = list(card.lst("decisions"))
    new_decisions = list(old_decisions)
    if add_decisions:
        for d in add_decisions:
            if d not in new_decisions:
                new_decisions.append(d)
    if new_decisions != old_decisions:
        updates["decisions"] = new_decisions
        diff_summary["decisions"] = {"old": old_decisions, "new": new_decisions}
        summary_bits.append(f"decisions(+{len(new_decisions) - len(old_decisions)})")

    # 4. Scalar field updates
    if set_status is not None and set_status != card.status:
        if card.status == "moved":
            raise ValueError(
                f"Refusing bulk set_status on moved card {epic.name}/{card.id}: "
                "use cns status --reopen to reopen closed/moved cards."
            )
        if card.status == "done" and not force:
            raise ValueError(
                f"Refusing bulk reopening of done card {epic.name}/{card.id} "
                f"(status='done' -> {set_status!r}): pass force=True or reopen individually via cns status --reopen."
            )
        updates["status"] = set_status
        diff_summary["status"] = {"old": card.status, "new": set_status}
        summary_bits.append(f"status={set_status}")

    if set_owner is not None:
        target_owner: str | None = None if set_owner == "" else set_owner
        if target_owner != card.opt("owner"):
            updates["owner"] = target_owner
            diff_summary["owner"] = {"old": card.opt("owner"), "new": target_owner}
            summary_bits.append(f"owner={target_owner or 'null'}")

    if set_lane is not None:
        target_lane: str | None = None if set_lane == "" else set_lane
        if target_lane != card.opt("lane"):
            updates["lane"] = target_lane
            diff_summary["lane"] = {"old": card.opt("lane"), "new": target_lane}
            summary_bits.append(f"lane={target_lane or 'null'}")

    if set_stage is not None:
        if not em._is_valid_stage(set_stage, eff_stages):
            raise ValueError(
                f"Invalid target stage {set_stage!r} for epic {epic.name}; "
                f"expected one of {', '.join(eff_stages)}"
            )
        if set_stage != card.stage:
            updates["stage"] = set_stage
            diff_summary["stage"] = {"old": card.stage, "new": set_stage}
            summary_bits.append(f"stage={set_stage}")

    if set_priority is not None:
        old_prio = card.meta.get("priority")
        if set_priority != old_prio:
            updates["priority"] = set_priority
            diff_summary["priority"] = {"old": old_prio, "new": set_priority}
            summary_bits.append(f"priority={set_priority}")

    if set_persona is not None:
        cur_persona = card.opt("persona")
        target_persona: str | None = None if set_persona == "" else set_persona
        if target_persona != cur_persona:
            if cur_persona:
                cur_p_obj = cns_security._lookup_exact_persona(cur_persona, repo_cfg)
                cur_is_ro = (cur_p_obj is None) or (cur_p_obj.get("can_edit_code", True) is False)
                if cur_is_ro:
                    if target_persona is None:
                        raise ValueError(
                            f"Refusing bulk clearing of read-only persona {cur_persona!r} on {epic.name}/{card.id}."
                        )
                    tgt_p_obj = cns_security._lookup_exact_persona(target_persona, repo_cfg)
                    if tgt_p_obj is None or tgt_p_obj.get("can_edit_code", True) is True:
                        raise ValueError(
                            f"Refusing bulk downgrade of read-only persona {cur_persona!r} "
                            f"to {target_persona!r} on {epic.name}/{card.id}."
                        )
            updates["persona"] = target_persona
            diff_summary["persona"] = {"old": cur_persona, "new": target_persona}
            summary_bits.append(f"persona={target_persona or 'null'}")

    if set_ac_format is not None:
        target_acf: str | None = None if set_ac_format == "" else set_ac_format
        if target_acf != card.opt("ac_format"):
            updates["ac_format"] = target_acf
            diff_summary["ac_format"] = {"old": card.opt("ac_format"), "new": target_acf}
            summary_bits.append(f"ac_format={target_acf or 'null'}")

    # 5. Title & non-History body text replacement
    old_title = card.title
    new_title = _apply_replace_text_rules(old_title, replace_text_rules) if replace_text_rules else old_title
    if new_title != old_title:
        if not new_title.strip():
            raise ValueError(f"replace_text would make title empty on {epic.name}/{card.id}")
        updates["title"] = new_title
        diff_summary["title"] = {"old": old_title, "new": new_title}
        summary_bits.append("title")

    new_body, body_changed = _rewrite_body_preserving_history(
        card.body,
        card_id=card.id,
        old_title=old_title,
        new_title=new_title,
        replace_rules=replace_text_rules,
    )
    if body_changed:
        diff_summary["body_text"] = {"changed": True}
        if "body" not in summary_bits:
            summary_bits.append("body")

    if not updates and not body_changed:
        return None

    updates["updated"] = today_str
    clean_note = _sanitize_history_note(note)
    desc = ", ".join(summary_bits)
    if clean_note:
        desc = f"{desc} — {clean_note}"
    history_entry = f"- {stamp_str} — bulk update: {desc}"
    final_body = _append_history_line(new_body, history_entry)

    raw_text = card.path.read_text(encoding="utf-8")
    orig_sha256 = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
    _fm_txt, _body_txt, fm_line_count = em.split_front_matter(raw_text)
    raw_lines = raw_text.split("\n")
    orig_fm_lines = raw_lines[1 : fm_line_count - 1]
    new_fm_lines = _rewrite_front_matter_lines(orig_fm_lines, updates, em=em)
    final_text = "\n".join(["---", *new_fm_lines, "---"]) + "\n" + final_body

    new_meta = dict(card.meta)
    for k, v in updates.items():
        if v is None and k not in _REQUIRED_NULLABLE_KEYS:
            new_meta.pop(k, None)
        else:
            new_meta[k] = v

    return {
        "uid": f"{epic.name}/{card.id}",
        "epic": epic.name,
        "card_id": card.id,
        "path": epic.display(card.path),
        "abs_path": card.path,
        "orig_sha256": orig_sha256,
        "changes": diff_summary,
        "history_entry": history_entry,
        "new_meta": new_meta,
        "new_body": final_body,
        "new_text": final_text,
    }


def run_bulk_card_operation(
    repo_root: Path | str,
    *,
    epic_paths: Sequence[Path | str] | Path | str | None = None,
    all_epics: bool = False,
    include_private: bool = False,
    ids: Sequence[str] | str | None = None,
    status_filter: Sequence[str] | str | None = None,
    stage_filter: Sequence[str] | str | None = None,
    tag_filter: Sequence[str] | str | None = None,
    lane_filter: Sequence[str] | str | None = None,
    owner_filter: Sequence[str] | str | None = None,
    persona_filter: Sequence[str] | str | None = None,
    match_text: str | None = None,
    add_tags: Sequence[str] = (),
    remove_tags: Sequence[str] = (),
    replace_tags: Sequence[str | tuple[str, str]] = (),
    set_status: str | None = None,
    set_owner: str | None = None,
    set_lane: str | None = None,
    set_stage: str | None = None,
    set_priority: int | None = None,
    set_persona: str | None = None,
    set_ac_format: str | None = None,
    add_related: Sequence[str] = (),
    remove_related: Sequence[str] = (),
    add_decisions: Sequence[str] = (),
    replace_text: Sequence[str | tuple[str, str]] = (),
    note: str = "",
    apply: bool = False,
    force: bool = False,
    epic_mod: Any | None = None,
) -> dict[str, Any]:
    """Preview (``apply=False``) or atomically apply (``apply=True``) safe bulk card updates."""
    em = _resolve_epic_mod(epic_mod)
    root = Path(repo_root).expanduser().resolve()
    repo_cfg = cns_config.load_repo_config(repo_root=root)

    # Validate mutation inputs up front (fail closed)
    clean_set_status: str | None = None
    if set_status is not None:
        clean_set_status = str(set_status).strip().lower()
        if clean_set_status in _DISALLOWED_BULK_STATUSES:
            raise ValueError(
                f"Refusing bulk set_status={clean_set_status!r}: cards must transition/claim individually "
                "via epic.py claim/status/promote/release with Skeptic and verification receipts."
            )
        if clean_set_status not in em.STATUSES:
            raise ValueError(
                f"Invalid set_status {set_status!r}; expected one of {', '.join(em.STATUSES)}"
            )

    clean_set_owner: str | None = None
    if set_owner is not None:
        raw_owner_s = str(set_owner)
        if "\x00" in raw_owner_s or "\n" in raw_owner_s or "\r" in raw_owner_s:
            raise ValueError("set_owner contains invalid control characters")
        clean_set_owner = raw_owner_s.strip()

    clean_set_lane: str | None = None
    if set_lane is not None:
        raw_lane_s = str(set_lane)
        if "\x00" in raw_lane_s or "\n" in raw_lane_s or "\r" in raw_lane_s:
            raise ValueError("set_lane contains invalid control characters")
        clean_set_lane = raw_lane_s.strip()

    clean_set_stage: str | None = None
    if set_stage is not None:
        clean_set_stage = str(set_stage).strip().upper()
        if not clean_set_stage:
            raise ValueError("set_stage must not be empty")

    if set_priority is not None and (isinstance(set_priority, bool) or not isinstance(set_priority, int)):
        raise ValueError(f"set_priority must be an integer, got {set_priority!r}")

    clean_set_persona: str | None = None
    if set_persona is not None:
        clean_set_persona = str(set_persona).strip()
        if clean_set_persona:
            if not _PERSONA_SLUG_RE.fullmatch(clean_set_persona):
                raise ValueError(f"Invalid set_persona {set_persona!r}")
            matched_persona = cns_security._lookup_exact_persona(clean_set_persona, repo_cfg)
            if matched_persona is None:
                raise ValueError(
                    f"Persona {clean_set_persona!r} is not enabled in eos/cns_repo_config.yaml; "
                    f"run 'epic.py personas enable {clean_set_persona}' first."
                )
            clean_set_persona = matched_persona["name"]

    clean_set_ac_format: str | None = None
    if set_ac_format is not None:
        clean_set_ac_format = str(set_ac_format).strip().lower()
        if clean_set_ac_format and not _AC_FORMAT_RE.fullmatch(clean_set_ac_format):
            raise ValueError(f"Invalid set_ac_format {set_ac_format!r}")

    clean_add_tags = _normalize_str_list(add_tags)
    clean_remove_tags = _normalize_str_list(remove_tags)
    parsed_replace_tags = _parse_replacement_pairs(replace_tags, param_name="replace_tags")
    clean_add_related = _normalize_str_list(add_related)
    clean_remove_related = _normalize_str_list(remove_related)
    clean_add_decisions = _normalize_str_list(add_decisions)
    parsed_replace_text = _parse_replacement_pairs(replace_text, param_name="replace_text")

    ids_set = _normalize_filter_set(ids)
    status_set = _normalize_filter_set(status_filter, lower=True)
    stage_set = _normalize_filter_set(stage_filter, upper=True)
    tag_set = _normalize_filter_set(tag_filter, lower=True)
    lane_set = _normalize_filter_set(lane_filter, lower=True)
    owner_set = _normalize_filter_set(owner_filter, lower=True)
    persona_set = _normalize_filter_set(persona_filter, lower=True)
    match_text_low = str(match_text).strip().lower() if match_text and str(match_text).strip() else None

    policy = cns_privacy.load_privacy_policy(root)
    configured_streams = cns_privacy._load_all_configured_streams(root)

    target_epics = _resolve_target_epics(
        root,
        em,
        epic_paths=epic_paths,
        all_epics=bool(all_epics),
        include_private=bool(include_private),
        policy=policy,
        configured_streams=configured_streams,
    )

    now = em.now_et()
    stamp_str = now.strftime("%Y-%m-%d %H:%M ET")
    today_str = now.strftime("%Y-%m-%d")

    matched_cards: list[dict[str, Any]] = []
    planned_changes: list[dict[str, Any]] = []
    skipped_claimed: list[dict[str, Any]] = []
    skipped_private_count = 0
    unchanged_count = 0
    epics_scanned = 0
    plans_by_epic: dict[Path, tuple[Any, list[dict[str, Any]]]] = {}

    for ep in target_epics:
        ep_is_priv = cns_backlog._is_epic_in_private_partition(
            ep,
            repo_root=root,
            policy=policy,
            configured_streams=configured_streams,
        )
        if ep_is_priv and not include_private:
            skipped_private_count += 1
            continue

        epics_scanned += 1
        eff_stages = em._effective_stages(root, include_local=ep_is_priv, epic_root=ep.root)
        cards, load_errs = em.load_cards(ep)
        if load_errs:
            raise em.CnsError(f"Cannot load epic {ep.name}: {'; '.join(load_errs[:3])}")

        ep_plans: list[dict[str, Any]] = []
        for card in cards.values():
            if card.error:
                continue
            if card.meta.get("archived") is True or card.meta.get("trashed") is True:
                continue
            c_is_priv = cns_backlog._is_card_in_private_partition(
                ep_is_priv,
                card,
                policy=policy,
                repo_root=root,
            )
            if c_is_priv and not include_private:
                skipped_private_count += 1
                continue

            if not _card_matches_filters(
                card,
                ids_set=ids_set,
                status_set=status_set,
                stage_set=stage_set,
                tag_set=tag_set,
                lane_set=lane_set,
                owner_set=owner_set,
                persona_set=persona_set,
                match_text_low=match_text_low,
            ):
                continue

            matched_cards.append({
                "uid": f"{ep.name}/{card.id}",
                "epic": ep.name,
                "card_id": card.id,
                "path": ep.display(card.path),
                "status": card.status,
            })

            if em.is_card_claimed(card):
                skipped_claimed.append({
                    "uid": f"{ep.name}/{card.id}",
                    "epic": ep.name,
                    "card_id": card.id,
                    "claimed_by": em.claimed_by(card) or "active worker",
                    "status": card.status,
                    "reason": "actively claimed",
                })
                continue

            plan = _plan_card_mutation(
                card,
                ep,
                root=root,
                em=em,
                eff_stages=eff_stages,
                add_tags=clean_add_tags,
                remove_tags=clean_remove_tags,
                replace_tags=parsed_replace_tags,
                set_status=clean_set_status,
                set_owner=clean_set_owner,
                set_lane=clean_set_lane,
                set_stage=clean_set_stage,
                set_priority=set_priority,
                set_persona=clean_set_persona,
                set_ac_format=clean_set_ac_format,
                add_related=clean_add_related,
                remove_related=clean_remove_related,
                add_decisions=clean_add_decisions,
                replace_text_rules=parsed_replace_text,
                note=note,
                stamp_str=stamp_str,
                today_str=today_str,
                force=bool(force),
                repo_cfg=repo_cfg,
            )
            if plan is None:
                unchanged_count += 1
                continue

            # Fail-closed PRIV-06 + write-privacy validation BEFORE writing anything
            if not c_is_priv:
                write_priv = cns_privacy.enforce_card_write_privacy(
                    root,
                    epic_root=ep.root,
                    card_id=card.id,
                    visibility=plan["new_meta"].get("visibility"),
                    stream_id=plan["new_meta"].get("stream"),
                    tags=plan["new_meta"].get("tags") or [],
                )
                if write_priv.get("decision") != "allow_tracked":
                    raise cns_privacy.PrivacyPolicyError(
                        f"Bulk edit blocked by privacy policy on {ep.name}/{card.id}: "
                        f"{'; '.join(write_priv.get('reasons') or [str(write_priv.get('decision'))])}",
                        decision=str(write_priv.get("decision") or "block_private_in_tracked_path"),
                        details={"uid": plan["uid"], "write_privacy": write_priv},
                    )
                p6_hits = cns_privacy.check_priv06_references(
                    root,
                    card_path=card.path,
                    meta=plan["new_meta"],
                    body=plan["new_body"],
                    policy=policy,
                    redact_findings=cns_privacy.resolve_redact_findings(None),
                )
                if p6_hits:
                    raise cns_privacy.PrivacyPolicyError(
                        p6_hits[0]["reason"],
                        decision="PRIV-06",
                        details={"uid": plan["uid"], "priv06": p6_hits},
                    )

            ep_plans.append(plan)
            planned_changes.append({
                "uid": plan["uid"],
                "epic": plan["epic"],
                "card_id": plan["card_id"],
                "path": plan["path"],
                "changes": plan["changes"],
                "history_entry": plan["history_entry"],
            })

        if ep_plans:
            plans_by_epic[Path(ep.root).expanduser().resolve()] = (ep, ep_plans)

    epics_touched = [ep.name for ep, _ in plans_by_epic.values()]
    validation_results: dict[str, dict[str, Any]] = {}
    rendered_results: dict[str, list[str]] = {}
    modified_cards: list[dict[str, Any]] = []

    if apply and plans_by_epic:
        for _ep_res in sorted(plans_by_epic):
            ep, ep_plans = plans_by_epic[_ep_res]
            with em.epic_lock(ep):
                target_paths = tuple(p["abs_path"] for p in ep_plans)
                snap = cns_backlog._snapshot_epic_files(ep, extra_paths=target_paths)
                try:
                    pre_val = em.validate(ep, strict=False)
                    pre_errors = set(pre_val.errors)
                    applied_for_ep: list[dict[str, Any]] = []

                    for plan in ep_plans:
                        cpath = plan["abs_path"]
                        if os.path.islink(str(cpath)) or cpath.is_symlink() or cpath.parent.is_symlink():
                            raise em.PathContainmentError(f"Refusing symlinked card path {cpath}")
                        current_text = cpath.read_text(encoding="utf-8")
                        current_sha = hashlib.sha256(current_text.encode("utf-8")).hexdigest()
                        if current_sha != plan["orig_sha256"]:
                            raise em.CnsError(
                                f"Concurrent modification conflict on {plan['uid']}: "
                                "card changed since planning snapshot; re-run bulk operation."
                            )
                        fresh = em.parse_card(cpath)
                        if fresh.error:
                            raise em.CnsError(f"{cpath.name}: {fresh.error}")
                        if em.is_card_claimed(fresh):
                            skipped_claimed.append({
                                "uid": plan["uid"],
                                "epic": plan["epic"],
                                "card_id": plan["card_id"],
                                "claimed_by": em.claimed_by(fresh) or "active worker",
                                "status": fresh.status,
                                "reason": "claimed concurrently before apply",
                            })
                            continue
                        fresh_ep_is_priv = cns_backlog._is_epic_in_private_partition(
                            ep,
                            repo_root=root,
                            policy=policy,
                            configured_streams=configured_streams,
                        )
                        fresh_is_priv = cns_backlog._is_card_in_private_partition(
                            fresh_ep_is_priv,
                            fresh,
                            policy=policy,
                            repo_root=root,
                        )
                        if fresh_is_priv and not include_private:
                            raise cns_privacy.PrivacyPolicyError(
                                f"Concurrent privacy upgrade blocked bulk edit on {plan['uid']}.",
                                decision="block_private_in_tracked_path",
                                details={"uid": plan["uid"]},
                            )
                        if not fresh_is_priv:
                            write_priv = cns_privacy.enforce_card_write_privacy(
                                root,
                                epic_root=ep.root,
                                card_id=fresh.id,
                                visibility=plan["new_meta"].get("visibility"),
                                stream_id=plan["new_meta"].get("stream"),
                                tags=plan["new_meta"].get("tags") or [],
                            )
                            if write_priv.get("decision") != "allow_tracked":
                                raise cns_privacy.PrivacyPolicyError(
                                    f"Bulk edit blocked by privacy policy on {ep.name}/{fresh.id}: "
                                    f"{'; '.join(write_priv.get('reasons') or [str(write_priv.get('decision'))])}",
                                    decision=str(write_priv.get("decision") or "block_private_in_tracked_path"),
                                    details={"uid": plan["uid"], "write_privacy": write_priv},
                                )
                            p6_hits = cns_privacy.check_priv06_references(
                                root,
                                card_path=cpath,
                                meta=plan["new_meta"],
                                body=plan["new_body"],
                                policy=policy,
                                redact_findings=cns_privacy.resolve_redact_findings(None),
                            )
                            if p6_hits:
                                raise cns_privacy.PrivacyPolicyError(
                                    p6_hits[0]["reason"],
                                    decision="PRIV-06",
                                    details={"uid": plan["uid"], "priv06": p6_hits},
                                )
                        atomic_write_text(cpath, plan["new_text"], encoding="utf-8")
                        applied_for_ep.append({
                            "uid": plan["uid"],
                            "epic": plan["epic"],
                            "card_id": plan["card_id"],
                            "path": plan["path"],
                            "changes": plan["changes"],
                            "history_entry": plan["history_entry"],
                        })

                    if applied_for_ep:
                        rendered_results[ep.name] = em.render_epic(ep)
                        rep = em.validate(ep, strict=True)
                        applied_ids = {item["card_id"] for item in applied_for_ep}
                        new_card_errors = [
                            err
                            for err in rep.errors
                            if err not in pre_errors
                            and any(
                                err.startswith(f"{cid}:") or err.startswith(f"{cid}.md:")
                                for cid in applied_ids
                            )
                        ]
                        if new_card_errors:
                            raise em.CnsError(
                                f"Bulk edit validation failed for {ep.name}: {'; '.join(new_card_errors[:3])}"
                            )
                        validation_results[ep.name] = {
                            "ok": bool(rep.ok),
                            "errors": list(rep.errors),
                            "warnings": list(rep.warnings),
                        }
                        modified_cards.extend(applied_for_ep)
                except BaseException:
                    cns_backlog._restore_snapshot(snap, root, (ep,))
                    raise

    return {
        "ok": True,
        "dry_run": not bool(apply),
        "apply": bool(apply),
        "repo_root": str(root),
        "epics_scanned": epics_scanned,
        "epics_touched": epics_touched,
        "matched_count": len(matched_cards),
        "modified_count": len(modified_cards) if apply else len(planned_changes),
        "unchanged_count": unchanged_count,
        "skipped_claimed_count": len(skipped_claimed),
        "skipped_private_count": skipped_private_count,
        "matched_cards": matched_cards,
        "planned_changes": planned_changes,
        "modified_cards": modified_cards,
        "skipped_claimed": skipped_claimed,
        "validation": validation_results,
        "rendered": rendered_results,
        "note": _sanitize_history_note(note),
    }


def format_bulk_report(result: dict[str, Any]) -> str:
    """Render a ``run_bulk_card_operation()`` result dict as human-readable text."""
    mode = "DRY-RUN (no files modified)" if result.get("dry_run", True) else "APPLIED"
    lines: list[str] = [
        f"# EOS Bulk Card Operation — {mode}",
        "",
        f"- **Epics scanned:** {result.get('epics_scanned', 0)}",
        f"- **Epics touched:** {', '.join(result.get('epics_touched') or []) or 'none'}",
        f"- **Matched cards:** {result.get('matched_count', 0)}",
        f"- **Planned/modified cards:** {result.get('modified_count', 0)}",
        f"- **Unchanged matched cards:** {result.get('unchanged_count', 0)}",
        f"- **Skipped (actively claimed):** {result.get('skipped_claimed_count', 0)}",
        f"- **Skipped (private excluded):** {result.get('skipped_private_count', 0)}",
    ]

    changes = result.get("modified_cards") if not result.get("dry_run", True) else result.get("planned_changes")
    if changes:
        lines.extend(["", "## Planned / Applied Changes", ""])
        for item in changes:
            keys = ", ".join(sorted((item.get("changes") or {}).keys()))
            lines.append(f"- `{item.get('uid', '')}` ({item.get('path', '')}): {keys}")

    skipped = result.get("skipped_claimed") or []
    if skipped:
        lines.extend(["", "## Skipped Claimed Cards", ""])
        for item in skipped:
            lines.append(
                f"- `{item.get('uid', '')}`: skipped ({item.get('reason', 'claimed')} by {item.get('claimed_by', 'worker')})"
            )

    val = result.get("validation") or {}
    if val:
        lines.extend(["", "## Validation Results", ""])
        for ep_name, rep in sorted(val.items()):
            status_lbl = "PASS" if rep.get("ok") else f"FAIL ({len(rep.get('errors') or [])} error(s))"
            lines.append(f"- `{ep_name}`: {status_lbl}")

    return "\n".join(lines) + "\n"


__all__ = [
    "format_bulk_report",
    "run_bulk_card_operation",
]
