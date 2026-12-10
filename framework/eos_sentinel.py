"""Crash-safe Swarm Chaining Sentinels for EOS Metaswarms.

Provides atomic, gitignored JSON sentinel records stored under
``<primary_repo_root>/.eos-board/sentinels/<slug>.json`` (automatically shared
across separate chats, IDEs, and linked ``git worktree`` checkouts on the same
machine without polluting ``git status``).

Use Sentinels to sequence independent overnight or multi-epic swarm sessions
across external exit gates that individual cards do not capture:

- Post-card ``git push`` + confirmed green CI (``ci_verified_green: true``)
- Fail-closed ``BLOCKED`` signaling with ``error_summary``
- Exact ``head_sha`` verification and ``high_water_marks`` numbering offsets

Exit-code convention for ``epic.py sentinel check``:
- ``0``: ``READY`` (and ``ci_verified_green`` is True if ``--require-ci``)
- ``2``: ``PENDING`` or missing (or ``ci_verified_green`` false with ``--require-ci``)
- ``3``: ``BLOCKED`` (downstream watcher should cancel its timer and alert human)
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

from _atomic import atomic_write_json
import eos_board

try:
    import eos_config  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - package-relative fallback
    try:
        from . import eos_config  # type: ignore[no-redef]
    except ImportError:  # pragma: no cover
        eos_config = None  # type: ignore[assignment]

SENTINELS_SUBDIR = "sentinels"
VALID_SENTINEL_STATUSES: tuple[str, ...] = ("PENDING", "READY", "BLOCKED")
SENTINEL_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
MAX_SENTINEL_BYTES = 128 * 1024


class SentinelError(ValueError):
    """Raised on invalid sentinel slug, status, or corrupted sentinel payload."""


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_slug(slug: str) -> str:
    clean = str(slug or "").strip()
    if (
        not clean
        or "\x00" in clean
        or "/" in clean
        or "\\" in clean
        or ".." in clean
        or not SENTINEL_SLUG_RE.match(clean)
    ):
        raise SentinelError(
            f"Invalid sentinel slug {slug!r}; must match {SENTINEL_SLUG_RE.pattern}"
        )
    return clean


def validate_status(status: str) -> str:
    clean = str(status or "").strip().upper()
    if clean not in VALID_SENTINEL_STATUSES:
        raise SentinelError(
            f"Invalid sentinel status {status!r}; expected one of {', '.join(VALID_SENTINEL_STATUSES)}"
        )
    return clean


def sentinels_dir(repo_root: Path | str) -> Path:
    return eos_board.board_dir(repo_root) / SENTINELS_SUBDIR


def sentinel_path(repo_root: Path | str, slug: str) -> Path:
    clean = validate_slug(slug)
    sdir = sentinels_dir(repo_root)
    candidate = sdir / f"{clean}.json"
    # Containment guard (defends against symlink tricks even after regex validation)
    try:
        candidate.resolve().relative_to(sdir.resolve())
    except ValueError as exc:
        raise SentinelError(f"Sentinel path escapes sentinels directory: {clean!r}") from exc
    return candidate


def _detect_git_head(repo_root: Path | str) -> str:
    try:
        proc = subprocess.run(
            ["git", "-C", str(Path(repo_root).expanduser().resolve()), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def parse_kv_pairs(pairs: list[str] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for raw in pairs or []:
        if "=" not in raw:
            raise SentinelError(f"Expected key=value pair, got {raw!r}")
        k, v = raw.split("=", 1)
        k = k.strip()
        v = v.strip()
        if not k:
            raise SentinelError(f"Empty key in pair {raw!r}")
        # Preserve ints cleanly for numeric high_water_marks while keeping zero-padded strings (e.g. '0104') as strings
        if re.fullmatch(r"0|[1-9][0-9]*", v):
            out[k] = int(v)
        else:
            out[k] = v
    return out


def set_sentinel(
    repo_root: Path | str,
    slug: str,
    *,
    status: str,
    head_sha: str | None = None,
    ci_verified_green: bool = False,
    completed_epics: list[str] | None = None,
    gates_passed: list[str] | None = None,
    ci_runs: dict[str, str] | None = None,
    high_water_marks: dict[str, Any] | None = None,
    next_series: str = "",
    by_agent: str = "coordinator",
    error_summary: str = "",
    notes: str = "",
    broadcast: bool = False,
) -> dict[str, Any]:
    """Atomically write a Swarm Chaining Sentinel JSON file under ``.eos-board/sentinels/``."""
    clean_slug = validate_slug(slug)
    clean_status = validate_status(status)
    resolved_head = str(head_sha).strip() if head_sha is not None and str(head_sha).strip() else _detect_git_head(repo_root)

    if clean_status == "BLOCKED" and not str(error_summary or "").strip():
        raise SentinelError("status='BLOCKED' requires a non-empty error_summary")

    record: dict[str, Any] = {
        "schema_version": 1,
        "slug": clean_slug,
        "status": clean_status,
        "head_sha": resolved_head,
        "ci_verified_green": bool(ci_verified_green),
        "completed_epics": [str(x).strip() for x in (completed_epics or []) if str(x).strip()],
        "gates_passed": [str(x).strip() for x in (gates_passed or []) if str(x).strip()],
        "ci_runs": {str(k).strip(): str(v).strip() for k, v in (ci_runs or {}).items() if str(k).strip()},
        "high_water_marks": {str(k).strip(): v for k, v in (high_water_marks or {}).items() if str(k).strip()},
        "next_series": str(next_series or "").strip(),
        "by_agent": str(by_agent or "coordinator").strip() or "coordinator",
        "error_summary": str(error_summary or "").strip(),
        "notes": str(notes or "").strip(),
        "updated_at_utc": _utc_iso(),
    }

    path = sentinel_path(repo_root, clean_slug)
    atomic_write_json(path, record, indent=2, ensure_ascii=False)

    if broadcast:
        msg_bits = [f"[sentinel:{clean_slug}] status={clean_status}"]
        if resolved_head:
            msg_bits.append(f"head={resolved_head[:12]}")
        if ci_verified_green:
            msg_bits.append("ci=green")
        if record["completed_epics"]:
            msg_bits.append("epics=" + ",".join(record["completed_epics"]))
        if record["error_summary"]:
            msg_bits.append(f"error={record['error_summary']}")
        elif record["notes"]:
            msg_bits.append(record["notes"])
        try:
            eos_board.post_message(
                repo_root,
                from_agent=record["by_agent"],
                message=" | ".join(msg_bits)[:1800],
                kind="handoff",
                sender_type="agent",
            )
        except Exception:
            # Broadcast is best-effort visibility; atomic local sentinel remains authoritative
            pass

    return {
        "ok": True,
        "path": str(path),
        "sentinel": record,
    }


def _read_sentinel_file(path: Path) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file():
        raise SentinelError(f"Sentinel file missing or unsafe: {path}")
    if path.stat().st_size > MAX_SENTINEL_BYTES:
        raise SentinelError(f"Sentinel file exceeds {MAX_SENTINEL_BYTES} bytes: {path}")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SentinelError(f"Corrupted sentinel JSON at {path}: {exc}") from exc
    if not isinstance(raw, dict):
        raise SentinelError(f"Sentinel payload must be a JSON object: {path}")
    return raw


def check_sentinel(
    repo_root: Path | str,
    slug: str,
    *,
    require_ci: bool = False,
    verify_head: bool = False,
) -> dict[str, Any]:
    """Read and evaluate a sentinel without mutating any state.

    Returns a dictionary including ``exit_code``:
    - ``0`` when READY (and CI/HEAD checks pass if requested)
    - ``2`` when missing, PENDING, or waiting on CI/HEAD
    - ``3`` when BLOCKED
    """
    clean_slug = validate_slug(slug)
    path = sentinel_path(repo_root, clean_slug)
    if not path.exists():
        return {
            "exists": False,
            "slug": clean_slug,
            "path": str(path),
            "status": "MISSING",
            "ready": False,
            "blocked": False,
            "exit_code": 2,
            "reason": "Sentinel does not exist yet; continue waiting.",
            "sentinel": None,
        }

    rec = _read_sentinel_file(path)
    st = str(rec.get("status") or "PENDING").strip().upper()
    ci_ok = bool(rec.get("ci_verified_green", False))
    sentinel_head = str(rec.get("head_sha") or "").strip()
    local_head = _detect_git_head(repo_root) if verify_head else ""
    head_matches = (not verify_head) or (bool(sentinel_head) and sentinel_head == local_head)

    if st == "BLOCKED":
        return {
            "exists": True,
            "slug": clean_slug,
            "path": str(path),
            "status": "BLOCKED",
            "ready": False,
            "blocked": True,
            "ci_verified_green": ci_ok,
            "head_matches_local": head_matches,
            "exit_code": 3,
            "reason": str(rec.get("error_summary") or "Upstream reported BLOCKED."),
            "sentinel": rec,
        }

    if st == "READY":
        if require_ci and not ci_ok:
            return {
                "exists": True,
                "slug": clean_slug,
                "path": str(path),
                "status": "READY",
                "ready": False,
                "blocked": False,
                "ci_verified_green": False,
                "head_matches_local": head_matches,
                "exit_code": 2,
                "reason": "Sentinel is READY but ci_verified_green is false (--require-ci).",
                "sentinel": rec,
            }
        if verify_head and not head_matches:
            return {
                "exists": True,
                "slug": clean_slug,
                "path": str(path),
                "status": "READY",
                "ready": False,
                "blocked": False,
                "ci_verified_green": ci_ok,
                "head_matches_local": False,
                "local_head": local_head,
                "exit_code": 2,
                "reason": f"Local HEAD ({local_head[:12] or '?'}) does not match sentinel head_sha ({sentinel_head[:12] or '?'}); fetch/fast-forward first.",
                "sentinel": rec,
            }
        return {
            "exists": True,
            "slug": clean_slug,
            "path": str(path),
            "status": "READY",
            "ready": True,
            "blocked": False,
            "ci_verified_green": ci_ok,
            "head_matches_local": head_matches,
            "exit_code": 0,
            "reason": "Sentinel is READY; safe to start downstream series.",
            "sentinel": rec,
        }

    return {
        "exists": True,
        "slug": clean_slug,
        "path": str(path),
        "status": st,
        "ready": False,
        "blocked": False,
        "ci_verified_green": ci_ok,
        "head_matches_local": head_matches,
        "exit_code": 2,
        "reason": f"Sentinel status is {st}; continue waiting.",
        "sentinel": rec,
    }


def list_sentinels(repo_root: Path | str) -> list[dict[str, Any]]:
    sdir = sentinels_dir(repo_root)
    if not sdir.is_dir() or sdir.is_symlink():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(sdir.glob("*.json")):
        if p.is_symlink() or not p.is_file():
            continue
        try:
            rec = _read_sentinel_file(p)
        except SentinelError:
            continue
        out.append(rec)
    return out


def clear_sentinel(repo_root: Path | str, slug: str) -> dict[str, Any]:
    clean_slug = validate_slug(slug)
    path = sentinel_path(repo_root, clean_slug)
    existed = path.is_file() and not path.is_symlink()
    if existed:
        path.unlink()
    return {
        "ok": True,
        "slug": clean_slug,
        "cleared": existed,
        "path": str(path),
    }


def format_sentinel_check(res: dict[str, Any]) -> str:
    st = res["status"]
    slug = res["slug"]
    lines = [f"sentinel {slug}: {st} — {res['reason']}"]
    rec = res.get("sentinel")
    if isinstance(rec, dict):
        if rec.get("head_sha"):
            lines.append(f"  head_sha:          {rec['head_sha']}")
        lines.append(f"  ci_verified_green: {bool(rec.get('ci_verified_green', False))}")
        if rec.get("completed_epics"):
            lines.append(f"  completed_epics:   {', '.join(rec['completed_epics'])}")
        if rec.get("gates_passed"):
            lines.append(f"  gates_passed:      {', '.join(rec['gates_passed'])}")
        if rec.get("high_water_marks"):
            lines.append(f"  high_water_marks:  {json.dumps(rec['high_water_marks'])}")
        if rec.get("next_series"):
            lines.append(f"  next_series:       {rec['next_series']}")
        if rec.get("error_summary"):
            lines.append(f"  error_summary:     {rec['error_summary']}")
        if rec.get("notes"):
            lines.append(f"  notes:             {rec['notes']}")
        if rec.get("updated_at_utc"):
            lines.append(f"  updated_at_utc:    {rec['updated_at_utc']}")
    return "\n".join(lines)


def _split_frontmatter_yaml(raw_text: str) -> dict[str, Any]:
    lines = raw_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return {}
    fm_body = "\n".join(lines[1:end_idx])
    if eos_config is not None:
        try:
            loaded = eos_config.yaml_safe_load(fm_body)
            return dict(loaded) if isinstance(loaded, dict) else {}
        except Exception:
            return {}
    out: dict[str, Any] = {}
    for ln in fm_body.splitlines():
        if ":" in ln and not ln.lstrip().startswith(("-", "#")):
            k, v = ln.split(":", 1)
            out[k.strip()] = v.strip().strip("'\"")
    return out


def _scan_epic_card_progress(repo_root: Path, epic_path: Path) -> tuple[str, int, int, int, int]:
    """Return ``(epic_id, done_count, total_count, in_progress_count, blocked_count)``."""
    eos_dir = epic_path / "_eos"
    epic_id = epic_path.name
    epic_md = eos_dir / "EPIC.md"
    if epic_md.is_file() and not epic_md.is_symlink():
        try:
            emeta = _split_frontmatter_yaml(epic_md.read_text(encoding="utf-8"))
            cand_id = str(emeta.get("id") or "").strip()
            if cand_id:
                epic_id = cand_id
        except OSError:
            pass

    ledger_stages = {"PAP", "CRM", "IDE", "WCH", "NOT", "D"}
    if eos_config is not None:
        ledger_stages = {str(s).upper() for s in getattr(eos_config, "CORE_LEDGER_STAGES", ledger_stages)}
        eff_fn = getattr(eos_config, "effective_ledger_stages", None)
        if callable(eff_fn):
            try:
                ledger_stages |= {str(s).upper() for s in eff_fn(repo_root)}
            except Exception:
                pass

    done_count = 0
    total_count = 0
    in_progress_count = 0
    blocked_count = 0

    work_dir = eos_dir / "work"
    if work_dir.is_dir() and not work_dir.is_symlink():
        for md_file in sorted(work_dir.glob("*.md")):
            if md_file.is_symlink() or not md_file.is_file():
                continue
            try:
                meta = _split_frontmatter_yaml(md_file.read_text(encoding="utf-8"))
            except OSError:
                continue
            if not meta:
                continue
            if meta.get("archived") is True or meta.get("trashed") is True:
                continue
            cid = str(meta.get("id") or md_file.stem).strip()
            stage = str(meta.get("stage") or (cid.split("-", 1)[0] if "-" in cid else "")).strip().upper()
            if stage in ledger_stages:
                continue
            status = str(meta.get("status") or "todo").strip().lower()
            if status in ("dropped", "moved"):
                continue
            total_count += 1
            if status == "done":
                done_count += 1
            elif status == "in_progress":
                in_progress_count += 1
            elif status == "blocked":
                blocked_count += 1

    return epic_id, done_count, total_count, in_progress_count, blocked_count


def sync_epic_auto_sentinel(
    repo_root: Path | str,
    epic_dir: Path | str,
    *,
    by_agent: str = "coordinator",
    trigger: str = "checkpoint",
) -> dict[str, Any]:
    """Maintain canonical gitignored ``.eos-board/sentinels/<epic_id_lower>.json``.

    - While cards remain open (``done < total``): maintains ``PENDING`` with live
      ``high_water_marks`` (``completed_cards``, ``total_cards``) and ``head_sha``,
      NEVER downgrading an explicit ``BLOCKED`` or ``READY + ci_verified_green=true``
      sentinel.
    - When ``done == total`` (and ``total > 0``, zero ``blocked``/``in_progress``):
      auto-promotes to ``READY`` with ``completed_epics: [EPIC_ID]`` and ``head_sha``,
      leaving ``ci_verified_green: false`` until explicitly confirmed via
      ``epic.py sentinel set <slug> --status READY --ci-green``.
    - Fail-safe if ``.eos-board/`` is read-only: logs a warning to stderr and never crashes.
    """
    resolved_root = Path(repo_root).expanduser().resolve()
    resolved_epic = Path(epic_dir).expanduser().resolve()
    epic_id, done_count, total_count, in_prog_count, blocked_count = _scan_epic_card_progress(
        resolved_root, resolved_epic
    )

    raw_slug = epic_id.lower()
    if SENTINEL_SLUG_RE.match(raw_slug) and ".." not in raw_slug:
        clean_slug = raw_slug
    else:
        clean_slug = re.sub(r"[^a-z0-9._-]+", "-", raw_slug).strip("._-") or "epic"
        clean_slug = validate_slug(clean_slug[:64])

    head_sha = _detect_git_head(resolved_root)
    existing: dict[str, Any] | None = None
    try:
        spath = sentinel_path(resolved_root, clean_slug)
        if spath.exists():
            existing = _read_sentinel_file(spath)
    except (OSError, SentinelError) as exc:
        print(f"WARN: auto-sentinel read skipped for {clean_slug}: {exc}", file=sys.stderr)
        return {
            "ok": False,
            "slug": clean_slug,
            "epic_id": epic_id,
            "warning": str(exc),
            "error": str(exc),
        }

    existing_status = str(existing.get("status") or "").strip().upper() if existing else ""
    existing_ci_green = bool(existing.get("ci_verified_green", False)) if existing else False
    existing_hwm = dict(existing.get("high_water_marks") or {}) if existing and isinstance(existing.get("high_water_marks"), dict) else {}
    existing_hwm["completed_cards"] = done_count
    existing_hwm["total_cards"] = total_count

    existing_epics = [str(x).strip() for x in (existing.get("completed_epics") or []) if str(x).strip()] if existing else []
    existing_gates = [str(x).strip() for x in (existing.get("gates_passed") or []) if str(x).strip()] if existing else []
    existing_ci_runs = dict(existing.get("ci_runs") or {}) if existing and isinstance(existing.get("ci_runs"), dict) else {}
    existing_next = str(existing.get("next_series") or "") if existing else ""
    existing_notes = str(existing.get("notes") or "") if existing else ""

    if existing_status == "BLOCKED":
        target_status = "BLOCKED"
        target_ci_green = existing_ci_green
        target_error = str(existing.get("error_summary") or "Upstream reported BLOCKED.")
        target_epics = existing_epics
        target_notes = existing_notes
    elif existing_status == "READY" and existing_ci_green:
        target_status = "READY"
        target_ci_green = True
        target_error = ""
        target_epics = existing_epics if epic_id in existing_epics else [*existing_epics, epic_id]
        target_notes = existing_notes
    else:
        all_done = total_count > 0 and done_count == total_count and in_prog_count == 0 and blocked_count == 0
        target_status = "READY" if all_done else "PENDING"
        target_ci_green = False
        target_error = ""
        if target_status == "READY":
            target_epics = existing_epics if epic_id in existing_epics else [*existing_epics, epic_id]
        else:
            target_epics = [e for e in existing_epics if e != epic_id]
        if existing_notes and not existing_notes.startswith("auto-sentinel ("):
            target_notes = existing_notes
        else:
            target_notes = f"auto-sentinel ({trigger}): {done_count}/{total_count} cards done"

    try:
        res = set_sentinel(
            resolved_root,
            clean_slug,
            status=target_status,
            head_sha=head_sha or (str(existing.get("head_sha") or "") if existing else ""),
            ci_verified_green=target_ci_green,
            completed_epics=target_epics,
            gates_passed=existing_gates,
            ci_runs=existing_ci_runs,
            high_water_marks=existing_hwm,
            next_series=existing_next,
            by_agent=by_agent,
            error_summary=target_error,
            notes=target_notes,
            broadcast=False,
        )
        res["epic_id"] = epic_id
        res["trigger"] = trigger
        return res
    except (OSError, SentinelError) as exc:
        print(f"WARN: auto-sentinel write skipped for {clean_slug}: {exc}", file=sys.stderr)
        return {
            "ok": False,
            "slug": clean_slug,
            "epic_id": epic_id,
            "warning": str(exc),
            "error": str(exc),
        }


__all__ = [
    "SENTINELS_SUBDIR",
    "SENTINEL_SLUG_RE",
    "SentinelError",
    "VALID_SENTINEL_STATUSES",
    "check_sentinel",
    "clear_sentinel",
    "format_sentinel_check",
    "list_sentinels",
    "parse_kv_pairs",
    "sentinel_path",
    "sentinels_dir",
    "set_sentinel",
    "sync_epic_auto_sentinel",
    "validate_slug",
    "validate_status",
]
