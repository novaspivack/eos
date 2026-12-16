"""Zero-CDN, zero-PII time-lapse build movie & SVG summary card compiler for EOS.

Pure Python 3.9+ stdlib + PyYAML + sibling EOS modules (zero network imports,
zero ``shell=True``, never reads ``.eos-local/reclaim-diffs/`` or ``OWNER_INBOX.md``).

Provides:
  - Pure formalizable finite gate ``evaluate_replay_export_filter()`` (exported
    to Lean 4 in ``CnsFormal/ReplayExportFilterMatrix.lean``).
  - Deterministic timeline compiler ``compile_replay_bundle()`` merging public
    card ``## History`` transitions, anonymized Git commit milestones (never
    ``%ae`` / ``%an``), ``verify-*.log`` & ``evidence_hashes`` SHA-256 receipts,
    anonymized ``.eos-board/`` coordination counters, and opt-in cost totals.
  - Standalone 1200x630 vector SVG summary card renderer ``render_replay_summary_svg()``.
  - Single-file, strict-CSP, zero-CDN HTML time-lapse compiler ``render_replay_html()``
    with fail-closed ``cns_site.check_public_secret_hygiene()`` verification.
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Sequence
from xml.sax.saxutils import escape as _xml_escape

import cns_config
import cns_privacy
from cns_version import CNS_VERSION


REPLAY_STREAM_VISIBILITIES: tuple[str, ...] = ("public", "private", "ops")
REPLAY_EVENT_CLASSES: tuple[str, ...] = (
    "card_transition",
    "git_commit",
    "verify_receipt",
    "coord_counter",
    "cost_summary",
    "board_raw",
    "owner_inbox",
    "repo_root",
    "unredacted_diff",
    "ops_pii",
)
REPLAY_MODULE_TYPES: tuple[str, ...] = (
    "core",
    "github_bridge",
    "experiments",
    "releases",
    "lean",
    "trackers",
    "ops",
)
REPLAY_EXPORT_VERDICTS: tuple[str, ...] = ("include_event", "strip_event")
VALID_REPLAY_THEMES: tuple[str, ...] = ("auto", "light", "dark")

_FORBIDDEN_EVENT_CLASSES: frozenset[str] = frozenset(
    {"board_raw", "owner_inbox", "repo_root", "unredacted_diff", "ops_pii"}
)

_ASSETS_DIR = Path(__file__).resolve().parent / "site_assets"
_REPLAY_TEMPLATE_PATH = _ASSETS_DIR / "replay.html"

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_BIDI_AND_TAG_RE = re.compile(r"[\u202a-\u202e\u2066-\u2069\u200e\u200f\u061c\U000E0000-\U000E007F]")
_JS_URI_RE = re.compile(r"(?i)\b(?:javascript|vbscript|data\s*:\s*text/html)\s*:")

_STATUS_TRANSITION_RE = re.compile(
    r"(?:→|->)\s*(todo|in_progress|blocked|done|deferred|moved|dropped)\b",
    re.IGNORECASE,
)
_CREATED_STATUS_RE = re.compile(
    r"\bcreated\s*\(\s*(todo|in_progress|blocked|done|deferred)\s*\)",
    re.IGNORECASE,
)
_AGENT_HISTORY_RE = re.compile(
    r"\bagent\s+@?([A-Za-z0-9_.-]+)\s+(?:assigned|claimed|released|verified)\b",
    re.IGNORECASE,
)
_ALT_HISTORY_LINE_RE = re.compile(
    r"^\s*[-*]\s+(\d{4}-\d{2}-\d{2}[T\s]\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:\s*(?:ET|EST|EDT|UTC|Z|[+-]\d{2}:?\d{2}))?)\s*(?:—|--|-|:)\s*(.+?)\s*$"
)
_VERIFY_LINE_RE = re.compile(r"^([A-Za-z0-9 ()_-]+?)\s*:\s*(.*)$")
_VERIFY_FILE_RE = re.compile(r"^verify-(.+)\.log$", re.IGNORECASE)
_EPIC_ID_RE = re.compile(r"\b(EPIC_\d+_[A-Z0-9]{2,8})\b", re.IGNORECASE)

_KIND_SORT_ORDER: dict[str, int] = {
    "card_transition": 0,
    "git_commit": 1,
    "verify_receipt": 2,
    "coord_counter": 3,
    "cost_summary": 4,
}


def evaluate_replay_export_filter(
    stream_visibility: str,
    event_class: str,
    module_type: str,
    include_cost: bool,
) -> str:
    """Pure finite decision gate for ``eos replay`` public event/artifact filtering.

    Unconditionally returns ``"strip_event"`` whenever:
      - ``stream_visibility != "public"`` (``"private"`` or ``"ops"``),
      - ``module_type == "ops"``, or
      - ``event_class`` is one of ``board_raw``, ``owner_inbox``, ``repo_root``,
        ``unredacted_diff``, or ``ops_pii``.
    Returns ``"strip_event"`` for ``event_class == "cost_summary"`` unless
    ``include_cost=True``. Otherwise returns ``"include_event"``.
    """
    if stream_visibility not in REPLAY_STREAM_VISIBILITIES:
        raise ValueError(f"Invalid stream_visibility: {stream_visibility!r}")
    if event_class not in REPLAY_EVENT_CLASSES:
        raise ValueError(f"Invalid event_class: {event_class!r}")
    if module_type not in REPLAY_MODULE_TYPES:
        raise ValueError(f"Invalid module_type: {module_type!r}")
    if not isinstance(include_cost, bool):
        raise ValueError(f"include_cost must be a bool, got {type(include_cost).__name__}")

    if stream_visibility != "public":
        return "strip_event"
    if module_type == "ops":
        return "strip_event"
    if event_class in _FORBIDDEN_EVENT_CLASSES:
        return "strip_event"
    if event_class == "cost_summary" and not include_cost:
        return "strip_event"
    return "include_event"


def _has_symlink_component(path: Path, *, stop_at: Path) -> bool:
    """Return True if ``path`` or any directory up to ``stop_at`` is a symlink."""
    cur = path
    while True:
        try:
            if cur.is_symlink():
                return True
        except OSError:
            return True
        if cur == stop_at or cur.parent == cur:
            break
        cur = cur.parent
    return False


def _sanitize_public_text(raw: Any, *, repo_root: Path | None = None, max_len: int = 240) -> str:
    """Strip secrets, emails, home/repo paths, BiDi/control chars, and script URIs."""
    import cns_site

    text = str(raw or "")
    text = _CONTROL_CHARS_RE.sub(" ", text)
    text = _BIDI_AND_TAG_RE.sub("", text)
    if repo_root is not None:
        resolved = str(Path(repo_root).expanduser().resolve())
        if len(resolved) > 3:
            text = text.replace(resolved, "[REPO]")
        raw_root = str(repo_root)
        if len(raw_root) > 3:
            text = text.replace(raw_root, "[REPO]")

    for label, pat in cns_site._PUBLIC_HYGIENE_PATTERNS:
        repl = "[REDACTED_EMAIL]" if "Email" in label else "[REDACTED]"
        text = pat.sub(repl, text)

    text = _JS_URI_RE.sub("blocked-uri:", text)
    text = re.sub(r"\s+", " ", text).strip()
    if max_len > 0 and len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def _sanitize_actor(raw: Any, *, repo_root: Path | None = None) -> str:
    import cns_site

    cleaned = cns_site._sanitize_public_actor(raw)
    if not cleaned:
        return ""
    return _sanitize_public_text(cleaned, repo_root=repo_root, max_len=64)


def _format_duration(seconds: float) -> str:
    secs = max(0, int(round(seconds)))
    if secs <= 0:
        return "0s"
    days, rem = divmod(secs, 86400)
    hours, rem = divmod(rem, 3600)
    mins, s = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h" if hours else f"{days}d"
    if hours > 0:
        return f"{hours}h {mins}m" if mins else f"{hours}h"
    if mins > 0:
        return f"{mins}m {s}s" if s else f"{mins}m"
    return f"{s}s"


def _parse_utc_epoch(ts_utc: str) -> float | None:
    s = str(ts_utc or "").strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt.timestamp()
    except ValueError:
        return None


def _parse_front_matter(path: Path) -> tuple[dict[str, Any], str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {}, ""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    for idx in range(1, len(lines)):
        if lines[idx].strip() in ("---", "..."):
            raw_fm = "\n".join(lines[1:idx])
            body = "\n".join(lines[idx + 1 :])
            try:
                loaded = cns_config.yaml_safe_load(raw_fm) or {}
                if isinstance(loaded, dict):
                    return {str(k): v for k, v in loaded.items()}, body
            except Exception:  # noqa: BLE001
                return {}, body
            return {}, body
    return {}, text


def _discover_candidate_epics(
    resolved_root: Path,
    epic_dirs: Sequence[Path | str] | None,
) -> list[Path]:
    import streams

    candidates: list[Path] = []
    seen: set[Path] = set()

    if epic_dirs is not None:
        for raw_dir in epic_dirs:
            p = Path(raw_dir)
            cand = p if p.is_absolute() else (resolved_root / p)
            try:
                if _has_symlink_component(cand, stop_at=resolved_root):
                    continue
                res = cand.resolve()
            except OSError:
                continue
            if not res.is_relative_to(resolved_root):
                continue
            if any((res / m / "EPIC.md").is_file() and (res / m / "work").is_dir() for m in ("_cns", "_eos")):
                if res not in seen:
                    seen.add(res)
                    candidates.append(res)
        return sorted(candidates, key=lambda item: item.as_posix())

    for ep in streams._discover_epic_dirs(resolved_root, max_depth=5, prune_nested_projects=True):
        try:
            if _has_symlink_component(ep, stop_at=resolved_root):
                continue
            res = ep.resolve()
        except OSError:
            continue
        if res.is_relative_to(resolved_root) and res not in seen:
            seen.add(res)
            candidates.append(res)
    return sorted(candidates, key=lambda item: item.as_posix())


def _parse_history_entries(body: str) -> list[dict[str, str]]:
    import streams

    entries = streams._parse_card_history(body)
    if entries:
        return entries

    # Fallback for ISO offsets like +00:00 / -05:00 in ## History
    out: list[dict[str, str]] = []
    for ln in streams._extract_section_lines(body, "History"):
        m = _ALT_HISTORY_LINE_RE.match(ln)
        if not m:
            continue
        ts_raw = m.group(1).strip()
        note = m.group(2).strip()
        ts_utc = streams.normalize_et_to_utc(ts_raw)
        if not ts_utc:
            continue
        actor_m = streams._HISTORY_ACTOR_RE.search(note) or _AGENT_HISTORY_RE.search(note)
        actor = actor_m.group(1).strip().rstrip(".,;]") if actor_m else ""
        out.append({"ts": ts_raw, "ts_utc": ts_utc, "actor": actor, "text": note})
    return out


def _extract_transition_status(note: str) -> str:
    m = _STATUS_TRANSITION_RE.search(note)
    if m:
        return m.group(1).lower()
    m_c = _CREATED_STATUS_RE.search(note)
    if m_c:
        return m_c.group(1).lower()
    return ""


def _extract_history_actor(note: str, parsed_actor: str, *, repo_root: Path) -> str:
    cand = parsed_actor
    if not cand:
        m = _AGENT_HISTORY_RE.search(note)
        if m:
            cand = m.group(1)
    return _sanitize_actor(cand, repo_root=repo_root)


def _compute_card_depths(cards: list[dict[str, Any]], edges: list[dict[str, Any]]) -> None:
    by_uid = {c["uid"]: c for c in cards}
    prereqs: dict[str, list[str]] = {c["uid"]: [] for c in cards}
    for e in edges:
        child_u = e["from"]
        parent_u = e["to"]
        if child_u in prereqs and parent_u in by_uid:
            prereqs[child_u].append(parent_u)

    memo: dict[str, int] = {}
    visiting: set[str] = set()

    def _depth(uid: str) -> int:
        if uid in memo:
            return memo[uid]
        if uid in visiting:
            return 0
        visiting.add(uid)
        ps = prereqs.get(uid) or []
        d = 0 if not ps else 1 + max(_depth(p) for p in ps)
        visiting.discard(uid)
        memo[uid] = d
        return d

    for c in cards:
        c["depth"] = _depth(c["uid"])


def _read_git_commits(resolved_root: Path) -> list[dict[str, str]]:
    """Read commit SHA, ISO timestamp, and subject only — strictly omitting %ae and %an."""
    if not (resolved_root / ".git").exists():
        return []
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(resolved_root),
                "log",
                "--reverse",
                "--max-count=500",
                "--format=%H%x1f%aI%x1f%s",
                "--date=iso-strict",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    commits: list[dict[str, str]] = []
    for line in proc.stdout.splitlines():
        parts = line.split("\x1f", 2)
        if len(parts) != 3:
            continue
        sha, iso_ts, subject = parts
        commits.append(
            {
                "sha": sha.strip(),
                "ts_raw": iso_ts.strip(),
                "subject": subject.strip(),
            }
        )
    return commits


def _parse_verify_log(
    path: Path,
    *,
    epic_obj: Any,
    card_meta: dict[str, Any],
    repo_root: Path,
) -> dict[str, Any] | None:
    import epic as epic_mod
    import streams

    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    fields: dict[str, str] = {}
    for line in raw_text.splitlines()[:40]:
        if line.startswith("--- STDOUT"):
            break
        m = _VERIFY_LINE_RE.match(line)
        if m:
            fields[m.group(1).strip().lower()] = m.group(2).strip()

    status = str(fields.get("status") or "PASS").strip().upper()
    if status not in ("PASS", "FAIL", "TIMEOUT"):
        status = "PASS" if fields.get("exit code") == "0" else "FAIL"
    try:
        exit_code = int(fields.get("exit code", "0"))
    except ValueError:
        exit_code = 0 if status == "PASS" else 1
    try:
        duration_s = round(max(0.0, float(fields.get("duration (s)", "0"))), 3)
    except ValueError:
        duration_s = 0.0

    ts_raw = fields.get("finished (utc)") or fields.get("started (utc)") or ""
    ts_utc = streams.normalize_et_to_utc(ts_raw)
    actor = _sanitize_actor(fields.get("agent") or card_meta.get("agent") or "", repo_root=repo_root)
    cmd_clean = _sanitize_public_text(fields.get("command") or "", repo_root=repo_root, max_len=140)

    digest = ""
    hash_verified = False
    try:
        digest = epic_mod.normalize_evidence_digest(epic_mod.hash_evidence_target(path))
    except Exception:  # noqa: BLE001
        digest = ""

    recorded_hashes = card_meta.get("evidence_hashes")
    if isinstance(recorded_hashes, dict) and digest:
        rel_disp = epic_obj.display(path).replace("\\", "/")
        try:
            rel_ep = path.resolve().relative_to(epic_obj.root.resolve()).as_posix()
        except ValueError:
            rel_ep = path.name
        rec = recorded_hashes.get(rel_ep) or recorded_hashes.get(rel_disp) or recorded_hashes.get(path.name)
        if rec:
            try:
                hash_verified = epic_mod.normalize_evidence_digest(str(rec)) == digest
            except Exception:  # noqa: BLE001
                hash_verified = False

    writer_fam = _sanitize_actor(
        fields.get("writer model family")
        or card_meta.get("writer_model_family")
        or card_meta.get("model_family")
        or "",
        repo_root=repo_root,
    )
    auditor_fam = _sanitize_actor(
        fields.get("auditor model family")
        or card_meta.get("auditor_model_family")
        or card_meta.get("skeptic_model_family")
        or "",
        repo_root=repo_root,
    )

    return {
        "ts_utc": ts_utc,
        "status": status,
        "exit_code": exit_code,
        "duration_s": duration_s,
        "actor": actor,
        "command": cmd_clean,
        "receipt_sha256": f"sha256:{digest}" if digest and not digest.startswith("sha256:") else digest,
        "hash_verified": hash_verified,
        "writer_model_family": writer_fam,
        "auditor_model_family": auditor_fam,
    }


def _classify_board_telemetry_line(obj: dict[str, Any]) -> str | None:
    """Classify a .eos-board/messages.jsonl record into an anonymized counter kind or None.

    Inspects text strictly in-memory for structural telemetry counters and NEVER
    returns message bodies, sender handles, invites, or moderation tokens.
    """
    ev_type = str(obj.get("event_type") or obj.get("coord_event") or "").strip().lower()
    if ev_type in ("collision_prevented", "retry_loop_caught", "board_pause", "board_resume"):
        return ev_type

    kind = str(obj.get("kind") or "").strip().lower()
    msg_low = str(obj.get("message") or "").lower()
    if "pause requested" in msg_low or "metaswarm paused" in msg_low or "⏸" in msg_low:
        return "board_pause"
    if "pause lifted" in msg_low or "▶" in msg_low and "resume" in msg_low:
        return "board_resume"
    if "retry loop" in msg_low or "retry_loop" in msg_low:
        return "retry_loop_caught"
    if kind in ("warning", "reservation", "escalation") and (
        "collision" in msg_low
        or "forkedsession" in msg_low
        or "reservation conflict" in msg_low
        or "owns_paths" in msg_low
    ):
        return "collision_prevented"
    return None


def _discover_nested_epics_under_dir(base_dir: Path, resolved_root: Path) -> list[Path]:
    """Walk ``base_dir`` safely (no symlink traversal) and return all nested epic directories."""
    found: list[Path] = []
    seen: set[Path] = set()
    try:
        if base_dir.is_symlink() or not base_dir.is_dir():
            return found
        res_base = base_dir.resolve()
        if not res_base.is_relative_to(resolved_root):
            return found
    except OSError:
        return found

    for dirpath, dirnames, _filenames in os.walk(res_base, followlinks=False):
        cur = Path(dirpath)
        try:
            res_cur = cur.resolve()
        except OSError:
            dirnames[:] = []
            continue
        if not res_cur.is_relative_to(resolved_root):
            dirnames[:] = []
            continue
        if any((res_cur / m / "EPIC.md").is_file() or (res_cur / m).is_dir() for m in ("_cns", "_eos")):
            if res_cur not in seen:
                seen.add(res_cur)
                found.append(res_cur)
            dirnames[:] = [d for d in sorted(dirnames) if d not in (".git", "__pycache__", "_cns", "_eos") and not (cur / d).is_symlink()]
            continue
        dirnames[:] = [d for d in sorted(dirnames) if d not in (".git", "__pycache__") and not (cur / d).is_symlink()]
    return found


def _text_or_path_mentions_excluded(
    text: str,
    *,
    excluded_epic_ids: set[str],
    excluded_stream_rels: set[str],
) -> bool:
    """Return True if ``text`` references ``.eos-local``, any excluded stream path, or any excluded epic ID."""
    s = str(text or "").strip()
    if not s:
        return False
    norm = s.replace("\\", "/")
    parts = [p for p in norm.split("/") if p]
    if ".cns-local" in parts or ".eos-local" in parts:
        return True
    norm_low = norm.lower().strip("/")
    for rel_p in excluded_stream_rels:
        rp = rel_p.lower().strip("/")
        if rp and (norm_low == rp or norm_low.startswith(rp + "/") or f"/{rp}/" in f"/{norm_low}/" or rp in norm_low):
            return True
    if excluded_epic_ids:
        ex_low = {e.lower() for e in excluded_epic_ids if e}
        if s.lower() in ex_low or Path(norm).name.lower() in ex_low:
            return True
        if any(p.lower() in ex_low for p in parts):
            return True
        for ep_m in _EPIC_ID_RE.findall(s):
            if ep_m.lower() in ex_low:
                return True
        for ex_id in excluded_epic_ids:
            if ex_id and re.search(rf"(?<![A-Za-z0-9_]){re.escape(ex_id)}(?![A-Za-z0-9_])", s, re.IGNORECASE):
                return True
    return False


def _collect_board_telemetry(
    resolved_root: Path,
    *,
    public_epic_ids: set[str],
    excluded_epic_ids: set[str],
    excluded_stream_rels: set[str],
    public_card_ids_by_epic: dict[str, set[str]],
    excluded_card_uids: set[str],
    excluded_card_ids: set[str],
    public_card_lookup: dict[str, list[str]],
    include_cost: bool,
) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """Read anonymized coordination counters from ``.eos-board/`` only.

    Strictly never reads ``invites.json``, ``moderation.json``, ``users.json``,
    ``.eos-local/reclaim-diffs/``, or ``OWNER_INBOX.md``.
    """
    import streams

    counters = {
        "collisions_prevented": 0,
        "retry_loops_caught": 0,
        "board_pauses": 0,
        "board_resumes": 0,
    }
    events: list[dict[str, Any]] = []

    bdir = cns_config.resolve_repo_state_dir(resolved_root, ".cns-board", ".eos-board")
    if not bdir.is_dir() or bdir.is_symlink():
        return counters, events

    if evaluate_replay_export_filter("public", "coord_counter", "core", include_cost) != "include_event":
        return counters, events

    # 1. Read .eos-board/control.json timestamps (never reason/by/checkins/revoked_members)
    ctrl_pause_ts = ""
    ctrl_resume_ts = ""
    ctrl_path = bdir / "control.json"
    if ctrl_path.is_file() and not ctrl_path.is_symlink():
        try:
            ctrl = json.loads(ctrl_path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, json.JSONDecodeError):
            ctrl = {}
        if isinstance(ctrl, dict):
            ctrl_pause_ts = streams.normalize_et_to_utc(ctrl.get("paused_at"))
            ctrl_resume_ts = streams.normalize_et_to_utc(ctrl.get("resumed_at"))

    # 2. Read .eos-board/messages.jsonl for anonymized counter events only
    saw_pause_msg = False
    saw_resume_msg = False
    mpath = bdir / "messages.jsonl"
    if mpath.is_file() and not mpath.is_symlink():
        try:
            raw_lines = mpath.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            raw_lines = []

        label_map = {
            "collision_prevented": "Collision prevented",
            "retry_loop_caught": "Retry loop caught",
            "board_pause": "Swarm paused",
            "board_resume": "Swarm resumed",
        }
        key_map = {
            "collision_prevented": "collisions_prevented",
            "retry_loop_caught": "retry_loops_caught",
            "board_pause": "board_pauses",
            "board_resume": "board_resumes",
        }

        for line in raw_lines[-2000:]:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue

            ckind = _classify_board_telemetry_line(obj)
            if ckind is None:
                continue

            raw_ep = str(obj.get("epic") or obj.get("to_epic") or "").strip()
            from_ep = str(obj.get("from_epic") or "").strip()
            raw_cid = str(obj.get("card") or "").strip()
            raw_msg = str(obj.get("message") or "")
            raw_path = str(obj.get("path") or obj.get("resource") or "").strip()
            owns_raw = obj.get("owns_paths") or obj.get("paths") or []
            owns_list = [str(x) for x in owns_raw] if isinstance(owns_raw, list) else [str(owns_raw)]
            if any(
                _text_or_path_mentions_excluded(
                    cand,
                    excluded_epic_ids=excluded_epic_ids,
                    excluded_stream_rels=excluded_stream_rels,
                )
                for cand in (raw_ep, from_ep, raw_path, raw_msg, *owns_list)
                if cand
            ):
                continue
            ep_norm = Path(raw_ep.replace("\\", "/")).name if raw_ep else ""
            if ep_norm and raw_cid and f"{ep_norm}/{raw_cid}" in excluded_card_uids:
                continue
            if not ep_norm and raw_cid and raw_cid in excluded_card_ids and raw_cid not in public_card_lookup:
                continue

            ep_out = ep_norm if ep_norm in public_epic_ids else ""
            card_uid_out = (
                f"{ep_out}/{raw_cid}"
                if ep_out and raw_cid and raw_cid in public_card_ids_by_epic.get(ep_out, set())
                else ""
            )
            ts_utc = streams.normalize_et_to_utc(
                obj.get("ts") or obj.get("created_at") or obj.get("timestamp") or ""
            )

            if ckind == "board_pause":
                saw_pause_msg = True
            elif ckind == "board_resume":
                saw_resume_msg = True

            counters[key_map[ckind]] += 1
            events.append(
                {
                    "ts_utc": ts_utc,
                    "kind": "coord_counter",
                    "epic_id": ep_out,
                    "card_uid": card_uid_out,
                    "stage": "",
                    "status": "",
                    "actor": "",
                    "title_sanitized": label_map[ckind],
                    "receipt_sha256": "",
                    "meta": {"counter_kind": ckind},
                }
            )

    if ctrl_pause_ts and not saw_pause_msg:
        counters["board_pauses"] += 1
        events.append(
            {
                "ts_utc": ctrl_pause_ts,
                "kind": "coord_counter",
                "epic_id": "",
                "card_uid": "",
                "stage": "",
                "status": "",
                "actor": "",
                "title_sanitized": "Swarm paused",
                "receipt_sha256": "",
                "meta": {"counter_kind": "board_pause"},
            }
        )
    if ctrl_resume_ts and not saw_resume_msg:
        counters["board_resumes"] += 1
        events.append(
            {
                "ts_utc": ctrl_resume_ts,
                "kind": "coord_counter",
                "epic_id": "",
                "card_uid": "",
                "stage": "",
                "status": "",
                "actor": "",
                "title_sanitized": "Swarm resumed",
                "receipt_sha256": "",
                "meta": {"counter_kind": "board_resume"},
            }
        )

    return counters, events


def compile_replay_bundle(
    repo_root: Path | str,
    epic_dirs: Sequence[Path | str] | None = None,
    *,
    include_cost: bool = False,
    theme: str = "auto",
) -> dict[str, Any]:
    """Compile a deterministic, zero-PII replay bundle for public EOS epics."""
    import epic as epic_mod
    import cns_site
    import streams

    if theme not in VALID_REPLAY_THEMES:
        raise ValueError(f"Invalid theme: {theme!r} (expected one of {VALID_REPLAY_THEMES})")

    resolved_root = Path(repo_root).expanduser().resolve()
    policy = cns_privacy.load_privacy_policy(resolved_root)
    configured_streams = cns_privacy._load_all_configured_streams(resolved_root)

    # Load shared repo config for project metadata only (never secrets/local paths)
    shared_cfg_path = cns_privacy._find_shared_repo_config_path(resolved_root)
    shared_cfg: dict[str, Any] = {}
    if shared_cfg_path is not None and not shared_cfg_path.is_symlink():
        try:
            loaded_cfg = cns_config.yaml_safe_load(shared_cfg_path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(loaded_cfg, dict):
                shared_cfg = loaded_cfg
        except Exception:  # noqa: BLE001
            shared_cfg = {}

    repo_id_raw = str(shared_cfg.get("repo_id") or resolved_root.name or "eos-repo").strip()
    repo_name_raw = str(shared_cfg.get("repo_name") or repo_id_raw).strip()

    candidate_epics = _discover_candidate_epics(resolved_root, epic_dirs)

    excluded_epic_ids: set[str] = set()
    excluded_stream_rels: set[str] = set()
    excluded_card_uids: set[str] = set()
    excluded_card_ids: set[str] = set()

    for s in configured_streams:
        is_priv_s = bool(s.get("private", False))
        s_cat = str(s.get("category") or "").strip().lower()
        s_id = str(s.get("id") or "").strip()
        is_ops_s = s_cat == "ops" or s_id.lower() == "ops"
        if is_priv_s or is_ops_s:
            for rel_p in cns_privacy._stream_paths(s, resolved_root):
                if rel_p:
                    excluded_stream_rels.add(rel_p)
                cand_ep = (resolved_root / rel_p).resolve()
                nested_eps = _discover_nested_epics_under_dir(cand_ep, resolved_root)
                if nested_eps:
                    for nep in nested_eps:
                        if nep.name:
                            excluded_epic_ids.add(nep.name)
                        try:
                            excluded_stream_rels.add(nep.relative_to(resolved_root).as_posix())
                        except ValueError:
                            pass
                elif cand_ep.name and ((cand_ep / "_cns").is_dir() or (cand_ep / "_eos").is_dir() or str(s.get("kind") or "") == "epic_stream"):
                    excluded_epic_ids.add(cand_ep.name)

    priv_storage = str(policy.get("private_storage_root") or cns_privacy.DEFAULT_PRIVATE_STORAGE_ROOT)
    for rel_extra in (priv_storage, ".cns-local/streams", ".eos-local/streams", "internal/founder-private"):
        clean_rel = str(rel_extra or "").strip().replace("\\", "/").strip("/")
        if clean_rel:
            excluded_stream_rels.add(clean_rel)
            base_extra = (resolved_root / clean_rel).resolve()
            for nep in _discover_nested_epics_under_dir(base_extra, resolved_root):
                if nep.name:
                    excluded_epic_ids.add(nep.name)
                try:
                    excluded_stream_rels.add(nep.relative_to(resolved_root).as_posix())
                except ValueError:
                    pass

    public_epics: list[dict[str, Any]] = []
    public_cards: list[dict[str, Any]] = []
    public_uids: set[str] = set()
    public_epic_ids: set[str] = set()
    public_card_ids_by_epic: dict[str, set[str]] = {}
    public_card_lookup: dict[str, list[str]] = {}

    raw_events: list[dict[str, Any]] = []
    actors_set: set[str] = set()
    verified_receipts_count = 0
    cross_model_verified_count = 0
    history_collisions = 0
    history_retries = 0
    public_yaml_tokens = 0
    public_yaml_cost = 0.0

    for ep_dir in candidate_epics:
        ep_id = ep_dir.name
        owning_stream = cns_privacy._resolve_stream_for_epic(ep_dir, resolved_root, configured_streams)
        ep_fm, _ = _parse_front_matter(cns_config.resolve_epic_meta_dir(ep_dir) / "EPIC.md")
        ep_vis_raw = str(ep_fm.get("visibility") or "").strip().lower()
        ep_cat = str(
            (owning_stream or {}).get("category")
            or ep_fm.get("category")
            or cns_privacy._infer_epic_category(ep_id, cns_privacy._rel_posix(ep_dir, resolved_root))
        ).strip().lower()
        ep_stream_id = str((owning_stream or {}).get("id") or ep_fm.get("stream") or "").strip()

        is_priv_ep = (
            cns_privacy.is_epic_in_private_stream(resolved_root, ep_dir)
            or ep_vis_raw == "private"
            or bool(ep_fm.get("private"))
            or cns_privacy.card_matches_private_policy(
                visibility=ep_vis_raw or None,
                stream_id=ep_stream_id or None,
                stream_category=ep_cat or None,
                tags=ep_fm.get("tags") if isinstance(ep_fm.get("tags"), list) else None,
                repo_root=resolved_root,
                policy=policy,
            )
        )
        is_ops_ep = ep_cat == "ops" or ep_stream_id.lower() == "ops"
        ep_vis = "private" if is_priv_ep else ("ops" if is_ops_ep else "public")
        ep_mod_t = "ops" if is_ops_ep else "core"
        if evaluate_replay_export_filter(ep_vis, "card_transition", ep_mod_t, bool(include_cost)) != "include_event":
            excluded_epic_ids.add(ep_id)
            continue

        epic_obj = epic_mod.Epic(ep_dir)
        ep_title = _sanitize_public_text(ep_fm.get("title") or epic_obj.name or ep_id, repo_root=resolved_root, max_len=140)
        ep_num_m = re.match(r"^EPIC_(\d+)(?:_|$)", ep_id, re.IGNORECASE)
        ep_num = int(ep_num_m.group(1)) if ep_num_m else 0

        public_epic_ids.add(ep_id)
        public_card_ids_by_epic.setdefault(ep_id, set())

        work_dir = cns_config.resolve_epic_meta_dir(ep_dir) / "work"
        ep_cards: list[dict[str, Any]] = []
        ep_card_meta_by_id: dict[str, dict[str, Any]] = {}

        for cpath in sorted(work_dir.glob("*.md")):
            if cpath.is_symlink() or not cpath.is_file():
                continue
            card = epic_mod.parse_card(cpath)
            if card.error:
                continue
            cid = card.id
            uid = f"{ep_id}/{cid}"
            c_vis_raw = str(card.opt("visibility") or "").strip().lower()
            c_cat = str(card.opt("category") or ep_cat or "").strip().lower()
            c_stream = str(card.opt("stream") or ep_stream_id or "").strip().lower()
            c_priv = (
                c_vis_raw == "private"
                or bool(card.meta.get("private"))
                or cns_privacy.card_matches_private_policy(
                    card_meta=card.meta,
                    stream_id=c_stream or None,
                    stream_category=c_cat or None,
                    repo_root=resolved_root,
                    policy=policy,
                )
            )
            c_ops = c_cat == "ops" or c_stream == "ops" or card.stage.upper() == "CRM"
            c_stream_vis = "private" if c_priv else ("ops" if c_ops else "public")
            c_mod_t = "ops" if c_ops else "core"

            if evaluate_replay_export_filter(c_stream_vis, "card_transition", c_mod_t, bool(include_cost)) != "include_event":
                excluded_card_uids.add(uid)
                excluded_card_ids.add(cid)
                continue

            public_uids.add(uid)
            public_card_ids_by_epic[ep_id].add(cid)
            public_card_lookup.setdefault(cid, []).append(uid)
            ep_card_meta_by_id[cid] = card.meta

            card_actor = _sanitize_actor(
                card.opt("agent") or card.opt("owner") or "",
                repo_root=resolved_root,
            )
            if card_actor:
                actors_set.add(card_actor)

            created_utc = streams.normalize_et_to_utc(card.opt("created_at") or card.opt("created"))
            claimed_utc = streams.normalize_et_to_utc(card.opt("claimed_at"))
            started_utc = streams.normalize_et_to_utc(card.opt("started_at") or card.opt("started"))
            updated_utc = streams.normalize_et_to_utc(card.opt("updated_at") or card.opt("updated"))
            completed_utc = streams.normalize_et_to_utc(
                card.opt("completed_at") or card.opt("completed") or card.opt("done_at")
            )

            history_entries = _parse_history_entries(card.body)
            if not completed_utc and card.status == "done":
                for h_entry in reversed(history_entries):
                    if _extract_transition_status(h_entry.get("text") or "") == "done" and h_entry.get("ts_utc"):
                        completed_utc = str(h_entry["ts_utc"])
                        break

            for h_idx, h_entry in enumerate(history_entries):
                ts_utc = str(h_entry.get("ts_utc") or "").strip()
                if not ts_utc:
                    continue
                note = str(h_entry.get("text") or "").strip()
                note_low = note.lower()
                if "retry loop" in note_low or "retry_loop" in note_low:
                    history_retries += 1
                if "collision" in note_low or "forkedsession" in note_low:
                    history_collisions += 1

                h_actor = _extract_history_actor(note, h_entry.get("actor") or "", repo_root=resolved_root)
                if not h_actor and _extract_transition_status(note) in ("in_progress", "done"):
                    h_actor = card_actor
                if h_actor:
                    actors_set.add(h_actor)

                trans_status = _extract_transition_status(note)
                raw_events.append(
                    {
                        "ts_utc": ts_utc,
                        "kind": "card_transition",
                        "epic_id": ep_id,
                        "card_uid": uid,
                        "stage": card.stage,
                        "status": trans_status,
                        "actor": h_actor,
                        "title_sanitized": _sanitize_public_text(f"{cid}: {note}", repo_root=resolved_root),
                        "receipt_sha256": "",
                        "meta": {
                            "card_id": cid,
                            "card_title": _sanitize_public_text(card.title, repo_root=resolved_root, max_len=120),
                        },
                        "_source_idx": h_idx,
                    }
                )

            if not history_entries:
                fallback_points = [
                    (created_utc, "todo", f"{cid}: created (todo)", ""),
                    (claimed_utc or started_utc, "in_progress", f"{cid}: started (in_progress)", card_actor),
                    (completed_utc, card.status if card.status == "done" else "", f"{cid}: {card.status}", card_actor),
                ]
                for fb_idx, (fb_ts, fb_st, fb_txt, fb_act) in enumerate(fallback_points):
                    if not fb_ts:
                        continue
                    raw_events.append(
                        {
                            "ts_utc": fb_ts,
                            "kind": "card_transition",
                            "epic_id": ep_id,
                            "card_uid": uid,
                            "stage": card.stage,
                            "status": fb_st,
                            "actor": fb_act,
                            "title_sanitized": _sanitize_public_text(fb_txt, repo_root=resolved_root),
                            "receipt_sha256": "",
                            "meta": {
                                "card_id": cid,
                                "card_title": _sanitize_public_text(card.title, repo_root=resolved_root, max_len=120),
                            },
                            "_source_idx": fb_idx,
                        }
                    )

            # Opt-in card YAML telemetry (tokens/cost_usd) ONLY when include_cost=True
            if include_cost and evaluate_replay_export_filter("public", "cost_summary", "core", True) == "include_event":
                raw_tel = card.meta.get("telemetry") if isinstance(card.meta.get("telemetry"), dict) else {}
                c_tok = streams._nonneg_int(raw_tel.get("tokens") if "tokens" in raw_tel else card.meta.get("tokens"))
                c_cost = streams._nonneg_float(raw_tel.get("cost_usd") if "cost_usd" in raw_tel else card.meta.get("cost_usd"))
                public_yaml_tokens += c_tok
                public_yaml_cost += c_cost

            raw_deps = []
            for dep in card.lst("depends_on"):
                dep_s = str(dep).strip()
                if not dep_s:
                    continue
                dep_uid = dep_s if "/" in dep_s else f"{ep_id}/{dep_s}"
                raw_deps.append(dep_uid)

            writer_fam = _sanitize_actor(
                card.opt("writer_model_family") or card.opt("model_family") or "",
                repo_root=resolved_root,
            )
            auditor_fam = _sanitize_actor(
                card.opt("auditor_model_family") or card.opt("skeptic_model_family") or "",
                repo_root=resolved_root,
            )
            is_bug = bool(epic_mod.is_bug_card(card))

            ep_cards.append(
                {
                    "uid": uid,
                    "id": cid,
                    "epic_id": ep_id,
                    "epic_num": ep_num,
                    "epic_title": ep_title,
                    "title": _sanitize_public_text(card.title or cid, repo_root=resolved_root, max_len=140),
                    "stage": card.stage,
                    "status": card.status,
                    "priority": streams._nonneg_int(card.meta.get("priority")),
                    "is_bug": is_bug,
                    "depth": 0,
                    "actor": card_actor,
                    "depends_on": raw_deps,
                    "created_at": created_utc,
                    "claimed_at": claimed_utc,
                    "started_at": started_utc,
                    "completed_at": completed_utc,
                    "updated_at": updated_utc,
                    "writer_model_family": writer_fam,
                    "auditor_model_family": auditor_fam,
                }
            )

        # Source (c): Verification receipts (evidence/verify-*.log & evidence_hashes)
        ev_dir = ep_dir / "evidence"
        if ev_dir.is_dir() and not ev_dir.is_symlink():
            if evaluate_replay_export_filter("public", "verify_receipt", "core", bool(include_cost)) == "include_event":
                for log_path in sorted(ev_dir.glob("verify-*.log")):
                    if log_path.is_symlink() or not log_path.is_file():
                        continue
                    vm = _VERIFY_FILE_RE.match(log_path.name)
                    if not vm:
                        continue
                    target_cid = vm.group(1).strip()
                    target_uid = f"{ep_id}/{target_cid}"
                    if target_uid in excluded_card_uids or target_cid in excluded_card_ids:
                        continue
                    if target_cid not in ep_card_meta_by_id:
                        continue
                    c_meta = ep_card_meta_by_id[target_cid]
                    parsed_log = _parse_verify_log(
                        log_path,
                        epic_obj=epic_obj,
                        card_meta=c_meta,
                        repo_root=resolved_root,
                    )
                    if not parsed_log:
                        continue
                    verified_receipts_count += 1
                    wfam = parsed_log["writer_model_family"]
                    afam = parsed_log["auditor_model_family"]
                    is_cross_model = bool(wfam and afam and wfam.lower() != afam.lower())
                    if is_cross_model:
                        cross_model_verified_count += 1
                    if parsed_log["actor"]:
                        actors_set.add(parsed_log["actor"])
                    badge = f" [{wfam} -> {afam}]" if is_cross_model else ""
                    raw_events.append(
                        {
                            "ts_utc": parsed_log["ts_utc"],
                            "kind": "verify_receipt",
                            "epic_id": ep_id,
                            "card_uid": target_uid,
                            "stage": str(c_meta.get("stage") or ""),
                            "status": "",
                            "actor": parsed_log["actor"],
                            "title_sanitized": _sanitize_public_text(
                                f"{target_cid}: verify {parsed_log['status']}{badge}",
                                repo_root=resolved_root,
                            ),
                            "receipt_sha256": parsed_log["receipt_sha256"],
                            "meta": {
                                "status": parsed_log["status"],
                                "exit_code": parsed_log["exit_code"],
                                "duration_s": parsed_log["duration_s"],
                                "hash_verified": parsed_log["hash_verified"],
                                "writer_model_family": wfam,
                                "auditor_model_family": afam,
                                "cross_model": is_cross_model,
                                "command": parsed_log["command"],
                            },
                            "_source_idx": 0,
                        }
                    )

        done_cnt = sum(1 for c in ep_cards if c["status"] == "done")
        in_prog_cnt = sum(1 for c in ep_cards if c["status"] == "in_progress")
        blocked_cnt = sum(1 for c in ep_cards if c["status"] == "blocked")
        todo_cnt = sum(1 for c in ep_cards if c["status"] == "todo")
        ep_status = (
            "blocked" if blocked_cnt > 0 else
            "in_progress" if in_prog_cnt > 0 else
            "todo" if todo_cnt > 0 else
            "done" if done_cnt > 0 else "empty"
        )
        public_epics.append(
            {
                "id": ep_id,
                "title": ep_title,
                "epic_num": ep_num,
                "stream_id": ep_stream_id,
                "status": ep_status,
                "cards_total": len(ep_cards),
                "cards_done": done_cnt,
            }
        )
        public_cards.extend(ep_cards)

    # Filter card depends_on strictly to public_uids and build DAG edges
    edges: list[dict[str, Any]] = []
    for c in public_cards:
        filtered_deps = [d for d in c["depends_on"] if d in public_uids]
        c["depends_on"] = filtered_deps
        for dep_uid in filtered_deps:
            dep_ep = dep_uid.split("/", 1)[0]
            edges.append(
                {
                    "from": c["uid"],
                    "to": dep_uid,
                    "rel": "depends_on",
                    "cross_epic": dep_ep != c["epic_id"],
                }
            )
    _compute_card_depths(public_cards, edges)

    # Source (b): Git commit milestones (never %ae or %an)
    commits_count = 0
    if evaluate_replay_export_filter("public", "git_commit", "core", bool(include_cost)) == "include_event":
        commit_card_ref_re = streams.card_id_ref_re(resolved_root, include_local=True)
        public_card_ref_re = streams.card_id_ref_re(resolved_root, include_local=False)
        priv_excl_prefixes = cns_config.private_exclusive_prefixes(repo_root=resolved_root)
        priv_excl_re = (
            re.compile(
                rf"\b(?:{'|'.join(re.escape(p) for p in sorted(priv_excl_prefixes))})-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\b"
            )
            if priv_excl_prefixes
            else None
        )
        for c_idx, commit in enumerate(_read_git_commits(resolved_root)):
            subj = commit["subject"]
            if _text_or_path_mentions_excluded(
                subj,
                excluded_epic_ids=excluded_epic_ids,
                excluded_stream_rels=excluded_stream_rels,
            ):
                continue
            if priv_excl_re is not None and priv_excl_re.search(subj):
                continue
            matched_ep = ""
            matched_uid = ""
            ep_matches = _EPIC_ID_RE.findall(subj)
            if ep_matches:
                if epic_dirs is not None and not any(m in public_epic_ids for m in ep_matches):
                    continue
                for cand_ep in ep_matches:
                    if cand_ep in public_epic_ids:
                        matched_ep = cand_ep
                        break
            # Check card ID references in commit subject (include_local=True for private exclusion)
            skip_commit_card = False
            for card_m in commit_card_ref_re.finditer(subj):
                ref_ep = card_m.group(1) or ""
                ref_cid = card_m.group(2)
                if ref_ep and f"{ref_ep}/{ref_cid}" in excluded_card_uids:
                    skip_commit_card = True
                    break
                if not ref_ep and ref_cid in excluded_card_ids:
                    skip_commit_card = True
                    break
            if not skip_commit_card:
                for card_m in public_card_ref_re.finditer(subj):
                    ref_ep = card_m.group(1) or ""
                    ref_cid = card_m.group(2)
                    if not matched_uid:
                        if ref_ep and ref_ep in public_epic_ids and ref_cid in public_card_ids_by_epic.get(ref_ep, set()):
                            matched_ep = ref_ep
                            matched_uid = f"{ref_ep}/{ref_cid}"
                        elif not ref_ep and ref_cid in public_card_lookup:
                            matched_uid = public_card_lookup[ref_cid][0]
                            matched_ep = matched_uid.split("/", 1)[0]
                            break
            if skip_commit_card:
                continue
            if epic_dirs is not None and not matched_ep and not matched_uid:
                continue

            ts_utc = streams.normalize_et_to_utc(commit["ts_raw"])
            if not ts_utc:
                continue
            commits_count += 1
            raw_events.append(
                {
                    "ts_utc": ts_utc,
                    "kind": "git_commit",
                    "epic_id": matched_ep,
                    "card_uid": matched_uid,
                    "stage": "",
                    "status": "",
                    "actor": "",
                    "title_sanitized": _sanitize_public_text(subj, repo_root=resolved_root, max_len=160),
                    "receipt_sha256": "",
                    "meta": {"commit_sha": commit["sha"][:12]},
                    "_source_idx": c_idx,
                }
            )

    # Source (d): Anonymized coordination telemetry counters from .eos-board/
    board_counters, board_events = _collect_board_telemetry(
        resolved_root,
        public_epic_ids=public_epic_ids,
        excluded_epic_ids=excluded_epic_ids,
        excluded_stream_rels=excluded_stream_rels,
        public_card_ids_by_epic=public_card_ids_by_epic,
        excluded_card_uids=excluded_card_uids,
        excluded_card_ids=excluded_card_ids,
        public_card_lookup=public_card_lookup,
        include_cost=bool(include_cost),
    )
    for b_idx, bev in enumerate(board_events):
        bev["_source_idx"] = b_idx
        raw_events.append(bev)

    collisions_prevented = board_counters["collisions_prevented"] + history_collisions
    retry_loops_caught = board_counters["retry_loops_caught"] + history_retries

    # Opt-in cost totals (strictly gated by evaluate_replay_export_filter)
    cost_included = evaluate_replay_export_filter("public", "cost_summary", "core", bool(include_cost)) == "include_event"
    total_tokens = 0
    total_cost_usd = 0.0
    if cost_included:
        import cns_device

        ledger_tokens = 0
        ledger_cost = 0.0
        try:
            ledger = cns_device.load_usage_ledger(resolved_root)
            for ev in ledger.get("events") or []:
                if not isinstance(ev, dict):
                    continue
                ev_uid = str(ev.get("card_uid") or "").strip()
                ev_ep = str(ev.get("epic_id") or "").strip()
                if ev_uid and ev_uid in public_uids:
                    ledger_tokens += streams._nonneg_int(ev.get("tokens"))
                    ledger_cost += streams._nonneg_float(ev.get("cost_usd"))
                elif not ev_uid and ev_ep and ev_ep in public_epic_ids:
                    ledger_tokens += streams._nonneg_int(ev.get("tokens"))
                    ledger_cost += streams._nonneg_float(ev.get("cost_usd"))
        except Exception:  # noqa: BLE001
            pass
        total_tokens = public_yaml_tokens + ledger_tokens
        total_cost_usd = round(public_yaml_cost + ledger_cost, 4)

    # Sort deterministically and assign sequential 1-based seq
    raw_events.sort(
        key=lambda ev: (
            str(ev.get("ts_utc") or "9999-99-99T99:99:99Z"),
            _KIND_SORT_ORDER.get(str(ev.get("kind") or ""), 99),
            str(ev.get("epic_id") or ""),
            str(ev.get("card_uid") or ""),
            int(ev.get("_source_idx") or 0),
            str(ev.get("title_sanitized") or ""),
            str(ev.get("receipt_sha256") or ""),
        )
    )
    events: list[dict[str, Any]] = []
    for idx, ev in enumerate(raw_events, start=1):
        ev_clean = {k: v for k, v in ev.items() if k != "_source_idx"}
        ev_clean["seq"] = idx
        events.append(ev_clean)

    all_ts = [ev["ts_utc"] for ev in events if ev.get("ts_utc")]
    for c in public_cards:
        for k in ("created_at", "claimed_at", "started_at", "completed_at", "updated_at"):
            if c.get(k):
                all_ts.append(c[k])
    all_ts_sorted = sorted(all_ts)
    started_at = all_ts_sorted[0] if all_ts_sorted else ""
    ended_at = all_ts_sorted[-1] if all_ts_sorted else ""

    t_start = _parse_utc_epoch(started_at)
    t_end = _parse_utc_epoch(ended_at)
    wall_secs = round(max(0.0, t_end - t_start), 2) if (t_start is not None and t_end is not None) else 0.0

    cards_done = sum(1 for c in public_cards if c["status"] == "done")
    cards_in_prog = sum(1 for c in public_cards if c["status"] == "in_progress")
    cards_blocked = sum(1 for c in public_cards if c["status"] == "blocked")
    cards_todo = sum(1 for c in public_cards if c["status"] == "todo")
    epics_done = sum(1 for e in public_epics if e["status"] == "done")

    actors_list = sorted(actors_set)
    summary: dict[str, Any] = {
        "epics_total": len(public_epics),
        "epics_done": epics_done,
        "cards_total": len(public_cards),
        "cards_done": cards_done,
        "cards_in_progress": cards_in_prog,
        "cards_blocked": cards_blocked,
        "cards_todo": cards_todo,
        "actors": actors_list,
        "actors_count": len(actors_list),
        "collisions_prevented": collisions_prevented,
        "retry_loops_caught": retry_loops_caught,
        "board_pauses": board_counters["board_pauses"],
        "board_resumes": board_counters["board_resumes"],
        "verified_receipts": verified_receipts_count,
        "cross_model_verified": cross_model_verified_count,
        "commits_count": commits_count,
        "events_count": len(events),
        "started_at": started_at,
        "ended_at": ended_at,
        "wall_duration_seconds": wall_secs,
        "wall_duration_label": _format_duration(wall_secs),
        "cost_included": cost_included,
    }
    if cost_included:
        summary["total_cost_usd"] = total_cost_usd
        summary["total_tokens"] = total_tokens

    replay_slug = (
        str(public_epics[0].get("id") or "all")
        if (epic_dirs is not None and len(epic_dirs) == 1 and len(public_epics) == 1)
        else "all"
    )
    replay_source_id = cns_config.format_source_id(
        resolved_root,
        "replay",
        replay_slug,
        repo_id=repo_id_raw,
    )

    bundle: dict[str, Any] = {
        "schema_version": 1,
        "generated_at": ended_at,
        "theme": theme,
        "include_cost": cost_included,
        "source_id": replay_source_id,
        "project": {
            "repo_id": _sanitize_public_text(repo_id_raw, repo_root=resolved_root, max_len=80),
            "title": _sanitize_public_text(repo_name_raw, repo_root=resolved_root, max_len=100),
            "cns_version": CNS_VERSION,
        },
        "summary": summary,
        "epics": public_epics,
        "cards": public_cards,
        "edges": edges,
        "events": events,
    }

    violations = cns_site.check_public_secret_hygiene(bundle, repo_root=resolved_root)
    if violations:
        raise cns_site.PublicExportHygieneError(
            "Refusing to emit replay bundle: " + "; ".join(violations)
        )
    return bundle


def render_replay_summary_svg(bundle: dict[str, Any], *, theme: str = "dark") -> str:
    """Render a standalone 1200x630 vector SVG summary card from a replay bundle."""
    import cns_site

    eff_theme = "light" if theme == "light" else "dark"
    if theme not in ("auto", "light", "dark"):
        raise ValueError(f"Invalid SVG theme: {theme!r}")

    violations = cns_site.check_public_secret_hygiene(bundle)
    if violations:
        raise cns_site.PublicExportHygieneError(
            "Refusing to render replay SVG: " + "; ".join(violations)
        )

    if eff_theme == "light":
        pal = {
            "bg": "#f4f6fa",
            "surface": "#ffffff",
            "elevated": "#f8fafc",
            "border": "#dce3ee",
            "text": "#0f172a",
            "muted": "#475569",
            "accent": "#2563eb",
            "ok": "#059669",
            "warn": "#d97706",
            "claimed": "#0284c7",
            "danger": "#dc2626",
            "purple": "#7c3aed",
            "track": "#e2e8f0",
        }
    else:
        pal = {
            "bg": "#0b101b",
            "surface": "#121928",
            "elevated": "#182235",
            "border": "#25334d",
            "text": "#f1f5f9",
            "muted": "#94a3b8",
            "accent": "#60a5fa",
            "ok": "#34d399",
            "warn": "#fbbf24",
            "claimed": "#22d3ee",
            "danger": "#f87171",
            "purple": "#a78bfa",
            "track": "#1f2b42",
        }

    def _x(val: Any) -> str:
        return _xml_escape(str(val or ""), {"'": "&apos;", '"': "&quot;"})

    proj = bundle.get("project") if isinstance(bundle.get("project"), dict) else {}
    summary = bundle.get("summary") if isinstance(bundle.get("summary"), dict) else {}
    epics = bundle.get("epics") if isinstance(bundle.get("epics"), list) else []
    cards = bundle.get("cards") if isinstance(bundle.get("cards"), list) else []

    repo_title = str(proj.get("title") or proj.get("repo_id") or "EOS Repository")
    if len(epics) == 1 and isinstance(epics[0], dict):
        ep_label = f"{epics[0].get('id', '')} — {epics[0].get('title', '')}".strip(" —")
    elif len(epics) > 1:
        ep_label = f"{len(epics)} Public Epics · {summary.get('events_count', 0)} Timeline Events"
    else:
        ep_label = "Public Swarm Timeline"
    if len(ep_label) > 74:
        ep_label = ep_label[:73].rstrip() + "…"

    cards_done = int(summary.get("cards_done") or 0)
    cards_total = int(summary.get("cards_total") or 0)
    pct = round((cards_done / cards_total) * 100) if cards_total > 0 else 0
    bar_w = int(round((1080 * pct) / 100)) if cards_total > 0 else 0

    actors_count = int(summary.get("actors_count") or 0)
    collisions = int(summary.get("collisions_prevented") or 0)
    retries = int(summary.get("retry_loops_caught") or 0)
    receipts = int(summary.get("verified_receipts") or 0)
    cross_model = int(summary.get("cross_model_verified") or 0)
    wall_label = str(summary.get("wall_duration_label") or _format_duration(float(summary.get("wall_duration_seconds") or 0)))

    include_cost = bool(bundle.get("include_cost")) and bool(summary.get("cost_included"))
    cost_usd = float(summary.get("total_cost_usd") or 0.0) if include_cost else 0.0
    total_tokens = int(summary.get("total_tokens") or 0) if include_cost else 0

    sans = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif"
    mono = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

    kpis = [
        ("CARDS COMPLETED", f"{cards_done} / {cards_total}", f"{pct}% completion", pal["ok"]),
        ("ACTIVE ACTORS", str(actors_count), "sanitized swarm actors", pal["accent"]),
        ("COLLISIONS PREVENTED", str(collisions), "path & session guards", pal["claimed"]),
        ("RETRY LOOPS CAUGHT", str(retries), "stall circuit-breakers", pal["warn"]),
        (
            "SHA-256 RECEIPTS",
            str(receipts),
            f"{cross_model} cross-model" if cross_model > 0 else "verified evidence logs",
            pal["purple"],
        ),
        ("WALL DURATION", wall_label, f"{int(summary.get('commits_count') or 0)} commits merged", pal["accent"]),
    ]

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630" role="img" aria-label="{_x(repo_title)} EOS Build Replay Summary">',
        f'<rect x="0" y="0" width="1200" height="630" fill="{pal["bg"]}" />',
        f'<rect x="28" y="28" width="1144" height="574" rx="18" fill="{pal["surface"]}" stroke="{pal["border"]}" stroke-width="1.5" />',
        # Top pill + brand badge
        f'<rect x="60" y="56" width="164" height="28" rx="14" fill="{pal["elevated"]}" stroke="{pal["accent"]}" stroke-width="1" />',
        f'<text x="142" y="74" text-anchor="middle" fill="{pal["accent"]}" font-family="{mono}" font-size="12" font-weight="700">EOS BUILD REPLAY</text>',
        f'<text x="1140" y="74" text-anchor="end" fill="{pal["muted"]}" font-family="{mono}" font-size="12">Built with EOS v{_x(proj.get("cns_version") or CNS_VERSION)}</text>',
    ]

    if include_cost:
        cost_txt = f"Recorded Cost: ${cost_usd:.2f} · {total_tokens:,} tok"
        parts.append(
            f'<rect x="760" y="54" width="236" height="30" rx="15" fill="{pal["elevated"]}" stroke="{pal["ok"]}" stroke-width="1" />'
        )
        parts.append(
            f'<text x="878" y="73" text-anchor="middle" fill="{pal["ok"]}" font-family="{mono}" font-size="11.5" font-weight="700">{_x(cost_txt)}</text>'
        )

    # Repo + epic headings
    parts.append(
        f'<text x="60" y="124" fill="{pal["text"]}" font-family="{sans}" font-size="30" font-weight="800">{_x(repo_title)}</text>'
    )
    parts.append(
        f'<text x="60" y="154" fill="{pal["muted"]}" font-family="{sans}" font-size="16" font-weight="500">{_x(ep_label)}</text>'
    )

    # Progress track
    parts.append(
        f'<rect x="60" y="178" width="1080" height="12" rx="6" fill="{pal["track"]}" />'
    )
    if bar_w > 0:
        parts.append(
            f'<rect x="60" y="178" width="{max(12, bar_w)}" height="12" rx="6" fill="{pal["ok"]}" />'
        )

    # 6 KPI cards (3 columns x 2 rows)
    card_w = 344
    card_h = 112
    gap_x = 24
    gap_y = 20
    start_x = 60
    start_y = 216
    for idx, (lbl, val, sub, accent_col) in enumerate(kpis):
        col = idx % 3
        row = idx // 3
        kx = start_x + col * (card_w + gap_x)
        ky = start_y + row * (card_h + gap_y)
        parts.append(
            f'<rect x="{kx}" y="{ky}" width="{card_w}" height="{card_h}" rx="12" fill="{pal["elevated"]}" stroke="{pal["border"]}" stroke-width="1" />'
        )
        parts.append(
            f'<rect x="{kx + 16}" y="{ky + 20}" width="4" height="72" rx="2" fill="{accent_col}" />'
        )
        parts.append(
            f'<text x="{kx + 32}" y="{ky + 34}" fill="{pal["muted"]}" font-family="{mono}" font-size="11" font-weight="700">{_x(lbl)}</text>'
        )
        parts.append(
            f'<text x="{kx + 32}" y="{ky + 72}" fill="{pal["text"]}" font-family="{sans}" font-size="30" font-weight="800">{_x(val)}</text>'
        )
        parts.append(
            f'<text x="{kx + 32}" y="{ky + 95}" fill="{pal["muted"]}" font-family="{sans}" font-size="12">{_x(sub)}</text>'
        )

    # Mini Subway Map station strip at bottom
    parts.append(
        f'<rect x="60" y="476" width="1080" height="96" rx="12" fill="{pal["elevated"]}" stroke="{pal["border"]}" stroke-width="1" />'
    )
    parts.append(
        f'<text x="80" y="500" fill="{pal["muted"]}" font-family="{mono}" font-size="11" font-weight="700">SUBWAY LINE SNAPSHOT</text>'
    )
    sample_cards = cards[:10]
    if sample_cards:
        rail_y = 536
        rail_start = 104
        rail_end = 1096
        step = (rail_end - rail_start) // max(1, len(sample_cards) - 1) if len(sample_cards) > 1 else 0
        if len(sample_cards) > 1:
            last_x = rail_start + step * (len(sample_cards) - 1)
            parts.append(
                f'<line x1="{rail_start}" y1="{rail_y}" x2="{last_x}" y2="{rail_y}" stroke="{pal["border"]}" stroke-width="4" stroke-linecap="round" />'
            )
        for s_idx, sc in enumerate(sample_cards):
            cx = rail_start + (step * s_idx if len(sample_cards) > 1 else 0)
            st = str(sc.get("status") or "todo").lower()
            sc_col = (
                pal["ok"] if st == "done" else
                pal["claimed"] if st == "in_progress" else
                pal["danger"] if st == "blocked" else
                pal["muted"]
            )
            cid_lbl = str(sc.get("id") or "")[:10]
            parts.append(
                f'<circle cx="{cx}" cy="{rail_y}" r="9" fill="{sc_col}" stroke="{pal["surface"]}" stroke-width="2.5" />'
            )
            parts.append(
                f'<text x="{cx}" y="{rail_y + 24}" text-anchor="middle" fill="{pal["muted"]}" font-family="{mono}" font-size="10.5">{_x(cid_lbl)}</text>'
            )
    else:
        parts.append(
            f'<text x="600" y="538" text-anchor="middle" fill="{pal["muted"]}" font-family="{sans}" font-size="13">No public cards recorded yet</text>'
        )

    source_id_val = re.sub(r"-{2,}", "-", str(bundle.get("source_id") or "").strip()).strip("-")
    if source_id_val:
        parts.append(f"<!-- cns-source-id: {source_id_val} -->")
    parts.append("</svg>")
    svg_out = "\n".join(parts)

    svg_violations = cns_site.check_public_secret_hygiene(svg_out)
    if svg_violations:
        raise cns_site.PublicExportHygieneError(
            "Refusing to emit replay SVG: " + "; ".join(svg_violations)
        )
    return svg_out


def render_replay_html(bundle: dict[str, Any], *, theme: str = "auto") -> str:
    """Compile a single-file, zero-CDN, strict-CSP interactive replay HTML page."""
    import cns_site

    if theme not in VALID_REPLAY_THEMES:
        raise ValueError(f"Invalid theme: {theme!r} (expected one of {VALID_REPLAY_THEMES})")

    violations = cns_site.check_public_secret_hygiene(bundle)
    if violations:
        raise cns_site.PublicExportHygieneError(
            "Refusing to render replay HTML: " + "; ".join(violations)
        )

    if not _REPLAY_TEMPLATE_PATH.is_file():
        raise FileNotFoundError(f"Missing replay template: {_REPLAY_TEMPLATE_PATH}")

    template = _REPLAY_TEMPLATE_PATH.read_text(encoding="utf-8")
    payload = dict(bundle)
    payload["theme"] = theme

    proj = payload.get("project") if isinstance(payload.get("project"), dict) else {}
    title_raw = str(proj.get("title") or proj.get("repo_id") or "EOS Build Replay")
    page_title = html.escape(f"{title_raw} — EOS Build Replay", quote=True)

    safe_json = cns_site._safe_json_for_script(payload)
    replacements = {
        "__EOS_REPLAY_TITLE__": page_title,
        "__EOS_REPLAY_BUNDLE_JSON__": safe_json,
    }
    rendered = re.sub(
        r"__EOS_REPLAY_TITLE__|__EOS_REPLAY_BUNDLE_JSON__",
        lambda m: replacements[m.group(0)],
        template,
    )
    source_id_val = re.sub(r"-{2,}", "-", str(bundle.get("source_id") or "").strip()).strip("-")
    if source_id_val:
        stamp_comment = f"<!-- cns-source-id: {source_id_val} -->"
        if "</html>" in rendered:
            head_part, tail_part = rendered.rsplit("</html>", 1)
            rendered = f"{head_part}{stamp_comment}\n</html>{tail_part}"
        else:
            rendered = f"{rendered}\n{stamp_comment}\n"

    html_violations = cns_site.check_public_secret_hygiene(rendered)
    if html_violations:
        raise cns_site.PublicExportHygieneError(
            "Refusing to emit replay HTML: " + "; ".join(html_violations)
        )
    return rendered
