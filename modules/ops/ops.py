#!/usr/bin/env python3
"""EOS optional ops module: CRM Outreach Cadence, Overdue Radar & Hard PII-Commit Guard.

Reuses core ``CRM`` ledger stage (``pipeline_stage``, ``contact``, ``org``,
``account``, ``last_touch``, ``next_due``), adds typed ``cadence_days: int`` and
``pii_redacted: bool``, exposes ``ops_due(repo_root, days=7)`` for Chief of Staff
MCP integration, provides ``epic.py ops due | touch | pii-scan``, and enforces
a hard PII-commit guard on Git-tracked / non-gitignored ``CRM-*`` cards.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "epic.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import cns_config  # noqa: E402
import cns_privacy  # noqa: E402
import cns_secret_patterns  # noqa: E402
import epic as epic_mod  # noqa: E402

MODULE_NAME = "ops"
CARD_SCHEMA: dict[str, str] = {
    "cadence_days": "int",
    "pii_redacted": "bool",
}

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_PHONE_US_RE = re.compile(r"(?<![\d-])(?:\+?1[-.\s])?(?:\(\d{3}\)[-.\s]?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?![\d-])")
_PHONE_INTL_RE = re.compile(r"(?<![\w-])\+[1-9]\d{0,2}[-.\s]\d{2,4}[-.\s]\d{3,4}[-.\s]\d{3,4}(?![\w-])")
_ADDRESS_RE = re.compile(
    r"(?i)\b\d{1,5}\s+(?:[A-Z][a-zA-Z0-9]+\s+){1,3}(?:Street|St\.?|Avenue|Ave\.?|Boulevard|Blvd\.?|Road|Rd\.?|Drive|Dr\.?|Lane|Ln\.?|Way|Court|Ct\.?)\b"
)
_SECRET_RES: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    ("secret_token", pat) for _lbl, pat in cns_secret_patterns.SECRET_PATTERNS
)


def _is_crm_card(card: Any) -> bool:
    return str(getattr(card, "stage", "") or "").upper() == "CRM" or str(getattr(card, "id", "") or "").upper().startswith("CRM-")


def _mask_pii_text(text: str | None) -> str | None:
    if text is None:
        return None
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", str(text))
    out = _SSN_RE.sub("[REDACTED_SSN]", out)
    out = _PHONE_US_RE.sub("[REDACTED_PHONE]", out)
    out = _PHONE_INTL_RE.sub("[REDACTED_PHONE]", out)
    out = _ADDRESS_RE.sub("[REDACTED_ADDRESS]", out)
    for _lbl, pat in _SECRET_RES:
        out = pat.sub("[REDACTED_TOKEN]", out)
    return out


def scan_text_for_pii(text: str) -> list[dict[str, Any]]:
    """Scan ``text`` for unredacted emails, phones, SSNs, postal addresses, and secret tokens."""
    findings: list[dict[str, Any]] = []
    patterns: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("email", _EMAIL_RE),
        ("ssn", _SSN_RE),
        ("phone", _PHONE_US_RE),
        ("phone", _PHONE_INTL_RE),
        ("postal_address", _ADDRESS_RE),
        *_SECRET_RES,
    )
    for lineno, line in enumerate(text.splitlines(), 1):
        for kind, pat in patterns:
            if pat.search(line):
                findings.append({"line": lineno, "kind": kind})
    return findings


def _git_repo_root(start: Path) -> Path | None:
    try:
        res = subprocess.run(
            ["git", "-C", str(start), "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return Path(res.stdout.strip()).resolve()
    except OSError:
        pass
    return None


def classify_git_visibility(repo_root: Path, file_path: Path) -> str:
    """Return ``'tracked'``, ``'unignored'``, ``'gitignored'``, or ``'no_git'``."""
    git_root = _git_repo_root(repo_root)
    if git_root is None:
        return "no_git"
    resolved_file = file_path.resolve()
    try:
        rel = resolved_file.relative_to(git_root).as_posix()
    except ValueError:
        return "no_git"

    tracked = subprocess.run(
        ["git", "-C", str(git_root), "ls-files", "--error-unmatch", rel],
        capture_output=True,
        text=True,
        check=False,
    )
    if tracked.returncode == 0:
        return "tracked"

    ignored = subprocess.run(
        ["git", "-C", str(git_root), "check-ignore", "-q", rel],
        capture_output=True,
        text=True,
        check=False,
    )
    if ignored.returncode == 0:
        return "gitignored"
    return "unignored"


def _private_epic_paths(repo_root: Path) -> set[Path]:
    root = repo_root.resolve()
    priv: set[Path] = set()
    try:
        scfg = cns_config.load_streams_config(repo_root=root)
    except Exception:
        return priv
    for s in scfg.get("streams") or []:
        if not isinstance(s, dict):
            continue
        if bool(s.get("private", False)):
            raw_p = str(s.get("path") or "").strip()
            if raw_p:
                priv.add((root / raw_p).resolve())
            for p in s.get("paths") or []:
                priv.add((root / str(p)).resolve())
    return priv


def _is_epic_private(ep_root: Path, priv_paths: set[Path], repo_root: Path | None = None) -> bool:
    res = ep_root.resolve()
    for p in priv_paths:
        if res == p or res.is_relative_to(p):
            return True
    if repo_root is not None:
        try:
            rel_parts = res.relative_to(repo_root.resolve()).parts
        except ValueError:
            rel_parts = res.parts
    else:
        rel_parts = res.parts
    parts_low = {part.lower() for part in rel_parts}
    return "founder-private" in parts_low or "private" in parts_low


_WALK_SKIP_DIRS = frozenset({
    ".git",
    ".hg",
    ".svn",
    ".cns-site",
    ".cns-board",
    ".cns-chat",
    ".cns-local",
    ".eos-site",
    ".eos-board",
    ".eos-chat",
    ".eos-local",
    ".pytest_cache",
    "__pycache__",
    "node_modules",
    "examples",
    "cns",
    "eos",
    ".lake",
})


def _discover_epics_with_privacy(repo_root: Path, epic_path: str | Path | None = None) -> list[tuple[Any, bool]]:
    root = repo_root.resolve()
    priv_paths = _private_epic_paths(root)
    if epic_path is not None:
        ep = epic_mod.load_epic(epic_path)
        return [(ep, _is_epic_private(Path(ep.root), priv_paths, root))]

    epics: list[Any] = []
    seen: set[Path] = set()
    import os as _os

    for dirpath, dirnames, _ in _os.walk(root, followlinks=False):
        cur = Path(dirpath)
        if any((cur / m / "EPIC.md").is_file() and (cur / m / "work").is_dir() for m in ("_cns", "_eos")):
            resolved = cur.resolve()
            if resolved not in seen:
                seen.add(resolved)
                try:
                    epics.append(epic_mod.load_epic(resolved))
                except epic_mod.CnsError:
                    pass
            dirnames[:] = [d for d in dirnames if d not in _WALK_SKIP_DIRS and d not in ("_cns", "_eos")]
            continue
        dirnames[:] = [d for d in dirnames if d not in _WALK_SKIP_DIRS]

    for p in priv_paths:
        if any((p / m / "EPIC.md").is_file() for m in ("_cns", "_eos")) and p not in seen:
            try:
                epics.append(epic_mod.load_epic(p))
                seen.add(p)
            except epic_mod.CnsError:
                pass
    return [(ep, _is_epic_private(Path(ep.root), priv_paths, root)) for ep in epics]


def _card_allows_repo_private_pii(
    repo_root: Path,
    card: Any,
    epic_root: Path,
    *,
    repo_posture: str,
    pin_valid: bool,
    configured_streams: list[dict[str, Any]],
) -> bool:
    """Return True if ``private_team``/``local_only`` posture + valid pin allows ``repo_private`` CRM PII."""
    if repo_posture not in ("private_team", "local_only") or not pin_valid:
        return False

    raw_vis = str(card.opt("visibility") or "").strip().lower()
    if raw_vis in ("private", "local_private", "public"):
        return False

    is_repo_private = raw_vis in ("repo_private", "tracked")
    if not is_repo_private:
        card_stream = str(card.opt("stream") or "").strip().lower()
        matched_stream = None
        if card_stream:
            matched_stream = next(
                (s for s in configured_streams if str(s.get("id") or "").strip().lower() == card_stream),
                None,
            )
        if matched_stream is None:
            matched_stream = cns_privacy._resolve_stream_for_epic(epic_root, repo_root, configured_streams)
        if matched_stream is not None:
            s_vis = str(
                matched_stream.get("_normalized_visibility") or matched_stream.get("visibility") or ""
            ).strip().lower()
            is_repo_private = s_vis in ("repo_private", "tracked")

    if not is_repo_private:
        return False

    local_only_cats = getattr(cns_privacy, "_LOCAL_PRIVATE_ONLY_CATEGORIES", frozenset())
    for tok in [
        card.opt("department") or "",
        card.opt("category") or "",
        *[str(t) for t in (card.lst("tags") or [])],
    ]:
        if str(tok).strip().lower() in local_only_cats:
            return False
    return True


def pii_scan(
    repo_root: Path,
    *,
    epic_path: str | Path | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    """Scan ``CRM-*`` cards for unredacted PII/secrets, parameterized by ``repo_posture``."""
    root = repo_root.resolve()
    try:
        policy = cns_privacy.load_privacy_policy(root)
        repo_posture = str(policy.get("repo_posture") or "private_may_publish").strip().lower()
        pin_valid = bool(cns_privacy.verify_repo_privacy_pin(root, policy).get("valid", True))
        configured_streams = cns_privacy._load_all_configured_streams(root)
    except cns_privacy.PrivacyPolicyError:
        repo_posture = "private_may_publish"
        pin_valid = False
        configured_streams = []

    epics = _discover_epics_with_privacy(root, epic_path)
    violations: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    scanned_cards = 0
    skipped_gitignored = 0

    for ep, _is_priv in epics:
        cards, _ = epic_mod.load_cards(ep)
        for c in cards.values():
            if getattr(c, "error", None) or not _is_crm_card(c):
                continue
            scanned_cards += 1
            vis = classify_git_visibility(root, Path(c.path))
            if vis == "gitignored":
                skipped_gitignored += 1
                continue
            raw_text = Path(c.path).read_text(encoding="utf-8")
            has_raw_cred = cns_secret_patterns.has_raw_credential(raw_text)
            findings = scan_text_for_pii(raw_text)
            redacted_flag = c.meta.get("pii_redacted") is True
            repo_private_allowed = (not has_raw_cred) and _card_allows_repo_private_pii(
                root,
                c,
                Path(ep.root),
                repo_posture=repo_posture,
                pin_valid=pin_valid,
                configured_streams=configured_streams,
            )
            if has_raw_cred or (findings and not repo_private_allowed):
                kinds = sorted({f["kind"] for f in findings} | ({"raw_credential"} if has_raw_cred else set()))
                violations.append(
                    {
                        "epic": ep.name,
                        "id": c.id,
                        "visibility": vis,
                        "repo_posture": repo_posture,
                        "pii_redacted": redacted_flag,
                        "kinds": kinds,
                        "finding_count": len(findings) if findings else 1,
                        "path": str(c.path),
                    }
                )
            elif strict and not redacted_flag and not repo_private_allowed:
                warnings.append(
                    {
                        "epic": ep.name,
                        "id": c.id,
                        "visibility": vis,
                        "reason": "clean public/tracked CRM card is missing pii_redacted: true",
                    }
                )

    return {
        "ok": len(violations) == 0,
        "strict": strict,
        "repo_posture": repo_posture,
        "scanned_cards": scanned_cards,
        "skipped_gitignored": skipped_gitignored,
        "violations": violations,
        "warnings": warnings,
    }


def validate(epic: Any, cards: dict[str, Any], rep: Any) -> None:
    """Enforce ``cadence_days`` positivity and posture-aware PII/secret guard on ``CRM-*`` cards."""
    repo_root = (epic.repo_root or epic.root).resolve()
    try:
        policy = cns_privacy.load_privacy_policy(repo_root)
        repo_posture = str(policy.get("repo_posture") or "private_may_publish").strip().lower()
        pin_valid = bool(cns_privacy.verify_repo_privacy_pin(repo_root, policy).get("valid", True))
        configured_streams = cns_privacy._load_all_configured_streams(repo_root)
    except cns_privacy.PrivacyPolicyError:
        repo_posture = "private_may_publish"
        pin_valid = False
        configured_streams = []

    for c in cards.values():
        if getattr(c, "error", None) or not _is_crm_card(c):
            continue
        cad = c.meta.get("cadence_days")
        if cad is not None and (isinstance(cad, bool) or not isinstance(cad, int) or cad <= 0):
            rep.errors.append(f"ops: {c.id}: cadence_days must be a positive integer")

        vis = classify_git_visibility(repo_root, Path(c.path))
        if vis == "gitignored":
            continue

        raw_text = Path(c.path).read_text(encoding="utf-8")
        has_raw_cred = cns_secret_patterns.has_raw_credential(raw_text)
        findings = scan_text_for_pii(raw_text)
        if has_raw_cred:
            rep.errors.append(
                f"ops: {c.id}: raw secret/credential, SSN, or payment PAN detected in {vis} CRM card "
                "(Layer-0 hard_never_commit across all postures); remove and rotate immediately"
            )
            continue

        repo_private_allowed = _card_allows_repo_private_pii(
            repo_root,
            c,
            Path(epic.root),
            repo_posture=repo_posture,
            pin_valid=pin_valid,
            configured_streams=configured_streams,
        )
        if findings and not repo_private_allowed:
            kinds = ", ".join(sorted({f["kind"] for f in findings}))
            rep.errors.append(
                f"ops: {c.id}: unredacted PII/secret ({kinds}) in {vis} CRM card (posture={repo_posture}); "
                "move to a gitignored private stream or redact and set pii_redacted: true"
            )
        elif not findings and c.meta.get("pii_redacted") is not True and not repo_private_allowed:
            rep.warnings.append(
                f"ops: {c.id}: {vis} CRM card is clean of PII; set `pii_redacted: true` explicitly to mark it safe for Git"
            )


def _parse_day(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return datetime.strptime(str(raw)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def ops_due(
    repo_root: Any,
    days: int = 7,
    *,
    epic_path: str | Path | None = None,
    include_closed: bool = False,
    exclude_private: bool = False,
    today: date | None = None,
) -> dict[str, Any]:
    """Return overdue & upcoming CRM follow-ups within ``days`` (clean callable for CLI & MCP)."""
    if isinstance(days, bool) or not isinstance(days, int) or days < 0:
        raise epic_mod.CnsError("days must be a non-negative integer")
    root = Path(repo_root).expanduser().resolve()
    ref_day = today or epic_mod.now_et().date()
    cutoff = ref_day + timedelta(days=days)
    policy = cns_privacy.load_privacy_policy(root) if exclude_private else {}

    items: list[dict[str, Any]] = []
    total_crm = 0

    for ep, is_priv in _discover_epics_with_privacy(root, epic_path):
        if exclude_private and is_priv:
            continue
        cards, _ = epic_mod.load_cards(ep)
        for c in cards.values():
            if getattr(c, "error", None) or not _is_crm_card(c):
                continue
            if exclude_private and cns_privacy.card_matches_private_policy(
                card_meta=c.meta, policy=policy, repo_root=root
            ):
                continue
            if not include_closed and not getattr(c, "is_open", True):
                continue
            total_crm += 1
            nd_str = c.opt("next_due")
            nd_day = _parse_day(nd_str)
            if nd_day is None or nd_day > cutoff:
                continue
            delta_days = (nd_day - ref_day).days
            items.append(
                {
                    "epic": ep.name,
                    "id": c.id,
                    "title": c.title,
                    "status": c.status,
                    "contact": c.opt("contact"),
                    "org": c.opt("org"),
                    "account": c.opt("account"),
                    "pipeline_stage": c.opt("pipeline_stage"),
                    "last_touch": c.opt("last_touch"),
                    "next_due": nd_str,
                    "cadence_days": c.meta.get("cadence_days"),
                    "days_until_due": delta_days,
                    "overdue": delta_days < 0,
                    "private": is_priv,
                    "card_path": str(Path(c.path).resolve().relative_to(root).as_posix()) if Path(c.path).resolve().is_relative_to(root) else str(c.path),
                }
            )

    items.sort(key=lambda r: (str(r.get("next_due") or ""), str(r.get("epic") or ""), epic_mod.natural_key(str(r.get("id") or ""))))
    return {
        "as_of": ref_day.strftime("%Y-%m-%d"),
        "window_days": days,
        "total_open_crm": total_crm,
        "due_count": len(items),
        "overdue_count": sum(1 for r in items if r["overdue"]),
        "due_soon_count": sum(1 for r in items if not r["overdue"]),
        "items": items,
    }


def touch_card(
    epic_path: str | Path,
    card_id: str,
    *,
    note: str = "",
    pipeline_stage: str | None = None,
    cadence_days: int | None = None,
    touch_date: str | None = None,
) -> dict[str, Any]:
    """Update ``last_touch`` and recompute ``next_due = last_touch + cadence_days`` on a ``CRM-*`` card."""
    ep = epic_mod.load_epic(epic_path)
    cards, load_errs = epic_mod.load_cards(ep)
    if load_errs:
        raise epic_mod.CnsError("; ".join(load_errs))
    if card_id not in cards:
        raise epic_mod.CnsError(f"CRM card {card_id!r} not found in {ep.name}")
    card = cards[card_id]

    if touch_date is not None:
        parsed = _parse_day(touch_date)
        if parsed is None:
            raise epic_mod.CnsError(f"--date {touch_date!r} must be YYYY-MM-DD")
        base_day = parsed
        last_touch_val = parsed.strftime("%Y-%m-%d")
    else:
        base_day = epic_mod.now_et().date()
        last_touch_val = base_day.strftime("%Y-%m-%d")

    eff_cadence = cadence_days if cadence_days is not None else card.meta.get("cadence_days")
    if eff_cadence is None:
        eff_cadence = 7
    if isinstance(eff_cadence, bool) or not isinstance(eff_cadence, int) or eff_cadence <= 0:
        raise epic_mod.CnsError(f"cadence_days must be a positive integer (got {eff_cadence!r})")

    next_due_val = (base_day + timedelta(days=eff_cadence)).strftime("%Y-%m-%d")
    updates: dict[str, Any] = {
        "last_touch": last_touch_val,
        "next_due": next_due_val,
    }
    if cadence_days is not None:
        updates["cadence_days"] = cadence_days
    if pipeline_stage is not None:
        updates["pipeline_stage"] = pipeline_stage.strip()

    hist_note = f"ops touch: last_touch={last_touch_val}, next_due={next_due_val} (+{eff_cadence}d)"
    if pipeline_stage is not None:
        hist_note += f", pipeline_stage={pipeline_stage.strip()}"
    if note.strip():
        hist_note += f" — {note.strip()}"

    path = epic_mod._mutate_unclaimed_card_front_matter(ep, card_id, updates, hist_note, allow_if_claimed=True)
    return {
        "epic": ep.name,
        "id": card_id,
        "last_touch": last_touch_val,
        "next_due": next_due_val,
        "cadence_days": eff_cadence,
        "pipeline_stage": updates.get("pipeline_stage", card.opt("pipeline_stage")),
        "path": str(path),
    }


def site_snapshot(repo_root: Any) -> dict[str, Any]:
    """Return strictly JSON-primitive Dashboard projection for ``snapshot['modules']['ops']``.

    Excludes ``private: true`` streams and masks any email/phone/token patterns so raw PII
    never leaks into generated dashboard snapshots.
    """
    root = Path(repo_root).expanduser().resolve()
    due = ops_due(root, days=7, exclude_private=True)
    scan = pii_scan(root)
    safe_items = []
    for item in due["items"]:
        safe_row = dict(item)
        for field in ("title", "contact", "org", "account"):
            safe_row[field] = _mask_pii_text(safe_row.get(field))
        safe_items.append(safe_row)
    return {
        "summary": {
            "open_public_crm": due["total_open_crm"],
            "due_count": due["due_count"],
            "overdue_count": due["overdue_count"],
            "due_soon_count": due["due_soon_count"],
            "pii_violations": len(scan["violations"]),
            "public_export_excluded": True,
        },
        "due_items": safe_items,
        "pii_scan_ok": scan["ok"],
    }


def _handle_ops_due(args: argparse.Namespace, _epic_mod: Any) -> int:
    repo_root = epic_mod._resolve_cli_repo_root(getattr(args, "repo", None))
    res = ops_due(
        repo_root,
        days=args.days,
        epic_path=args.epic,
        exclude_private=args.exclude_private,
    )
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"ops due (window={res['window_days']}d, as_of={res['as_of']}): {res['due_count']} due ({res['overdue_count']} overdue)")
        for it in res["items"]:
            flag = "OVERDUE" if it["overdue"] else f"in {it['days_until_due']}d"
            print(f"  [{flag}] {it['epic']}/{it['id']} — {it['title']} (next_due={it['next_due']}, stage={it['pipeline_stage'] or 'none'})")
    return 0


def _handle_ops_touch(args: argparse.Namespace, _epic_mod: Any) -> int:
    res = touch_card(
        args.epic,
        args.crm_id,
        note=args.note,
        pipeline_stage=args.pipeline_stage,
        cadence_days=args.cadence_days,
        touch_date=args.date,
    )
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"touched {res['epic']}/{res['id']}: last_touch={res['last_touch']}, next_due={res['next_due']} (+{res['cadence_days']}d)")
    return 0


def _handle_ops_pii_scan(args: argparse.Namespace, _epic_mod: Any) -> int:
    repo_root = epic_mod._resolve_cli_repo_root(getattr(args, "repo", None))
    res = pii_scan(repo_root, epic_path=args.epic, strict=args.strict)
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(
            f"ops pii-scan: scanned={res['scanned_cards']} skipped_gitignored={res['skipped_gitignored']} "
            f"violations={len(res['violations'])} warnings={len(res['warnings'])}"
        )
        for v in res["violations"]:
            print(f"  VIOLATION: {v['epic']}/{v['id']} ({v['visibility']}): {', '.join(v['kinds'])}")
        for w in res["warnings"]:
            print(f"  WARN:      {w['epic']}/{w['id']}: {w['reason']}")
    return 0 if res["ok"] else 1


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py ops due | touch | pii-scan``."""
    ops_p = subparsers.add_parser("ops", help="CRM outreach cadence, overdue radar, and PII commit guard")
    ops_sub = ops_p.add_subparsers(dest="ops_cmd", required=True)

    due_p = ops_sub.add_parser("due", help="list overdue and upcoming CRM follow-ups")
    due_p.add_argument("--days", type=int, default=7, help="lookahead window in days (default: 7)")
    due_p.add_argument("--epic", type=Path, default=None, help="optional epic folder filter")
    due_p.add_argument("--repo", type=Path, default=None, help="repository root")
    due_p.add_argument("--exclude-private", dest="exclude_private", action="store_true", help="exclude private streams")
    due_p.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    due_p.set_defaults(_module_handler=_handle_ops_due)

    touch_p = ops_sub.add_parser("touch", parents=[common_parent], help="record a CRM touchpoint and recompute next_due")
    touch_p.add_argument("crm_id", help="CRM-* card ID")
    touch_p.add_argument("--note", default="", help="touchpoint note appended to History")
    touch_p.add_argument("--pipeline-stage", dest="pipeline_stage", default=None, help="optional updated pipeline_stage")
    touch_p.add_argument("--cadence-days", dest="cadence_days", type=int, default=None, help="override cadence_days")
    touch_p.add_argument("--date", default=None, help="touch date YYYY-MM-DD (default: today)")
    touch_p.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    touch_p.set_defaults(_module_handler=_handle_ops_touch)

    scan_p = ops_sub.add_parser("pii-scan", help="scan Git-tracked / non-gitignored CRM cards for unredacted PII or secrets")
    scan_p.add_argument("--strict", action="store_true", help="also warn on public CRM cards missing pii_redacted: true")
    scan_p.add_argument("--epic", type=Path, default=None, help="optional epic folder filter")
    scan_p.add_argument("--repo", type=Path, default=None, help="repository root")
    scan_p.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    scan_p.set_defaults(_module_handler=_handle_ops_pii_scan)
