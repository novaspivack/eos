#!/usr/bin/env python3
"""EOS optional experiments module: Eval Ledger & AutoResearch optimization ratchet.

Supports deterministic mechanical oracles (ML validation loss, Lean 4 proof-kernel
``sorry`` burndown, extremal math / counterexample search, mathematical physics /
SymPy residuals, circuit bounds) with locked ``eval_script_sha256`` verification,
dual ``greedy`` / ``beam`` selection, append-only ``_eos/experiments/ledger.jsonl``,
and non-destructive discard restoration on declared ``editable_paths``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime, timezone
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
import cns_security  # noqa: E402
import cns_trust  # noqa: E402
import epic as epic_mod  # noqa: E402

MODULE_NAME = "experiments"
EXTRA_STAGES: tuple[str, ...] = ("EXP",)

CARD_SCHEMA: dict[str, str] = {
    "metric_name": "str",
    "metric_direction": "enum:min,max",
    "strategy": "enum:greedy,beam",
    "beam_width": "int",
    "oracle_type": "enum:mechanical,benchmark,proof_kernel",
    "eval_cmd": "str",
    "eval_script_sha256": "str",
    "timeout_sec": "int",
    "editable_paths": "list[str]",
    "baseline_sha": "str",
    "baseline_value": "float",
    "candidate_value": "float",
    "keep_decision": "enum:pending,keep,discard,beam_keep",
    "parent_exp": "str",
    "wave": "int",
    "platform": "str",
}

_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_GIT_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_D_ID_RE = re.compile(r"^D-\d{8}-\d{2,}$")
_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*")
_INLINE_EXEC_FLAG_RE = re.compile(r"^-(?:[cm].*|[A-Za-z]*[cm][A-Za-z]*)$")
_GOODHART_RE = re.compile(
    r"(?i)\b(?:llm[_ -]?as[_ -]?judge|llm[_ -]?judge|judge[_ -]?prompt|"
    r"gpt[_ -]?score|claude[_ -]?score|subjective[_ -]?score|rubric[_ -]?llm)\b"
)
_INTERPRETERS = frozenset(
    {"python", "python3", "pypy3", "bash", "sh", "zsh", "env", "pytest", "lake", "node", "ruby", "perl"}
)
_SCRIPT_EXTS = frozenset({".py", ".sh", ".lean", ".js", ".mjs", ".rb", ".pl"})
_PLATFORM_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def normalize_platform(raw: Any) -> str | None:
    """Validate and normalize an optional hardware ``platform`` tag (safe ASCII slug <= 64 chars)."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise epic_mod.CnsError("platform must be a safe ASCII slug/token up to 64 chars, not a boolean")
    s = str(raw).strip()
    if not s:
        return None
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in s):
        raise epic_mod.CnsError(
            f"Invalid platform {raw!r}; control characters are forbidden"
        )
    s = re.sub(r" +", "-", s)
    if (
        not s.isascii()
        or ".." in s
        or "/" in s
        or "\\" in s
        or len(s) > 64
        or not _PLATFORM_RE.fullmatch(s)
    ):
        raise epic_mod.CnsError(
            f"Invalid platform {raw!r}; expected safe ASCII slug/token up to 64 chars (A-Za-z0-9._-)"
        )
    return s


def _safe_card_platform(raw: Any) -> str | None:
    """Read optional card/ledger ``platform`` without crashing read-only projections on malformed legacy values."""
    try:
        return normalize_platform(raw)
    except epic_mod.CnsError:
        return None


def _is_exp_card(card: Any) -> bool:
    return str(getattr(card, "stage", "") or "").upper() == "EXP" or str(getattr(card, "id", "") or "").upper().startswith("EXP-")


def _safe_resolve_under_root(repo_root: Path, raw_path: str) -> Path:
    root = repo_root.resolve()
    clean = str(raw_path or "").strip()
    if not clean or clean.startswith("~"):
        raise epic_mod.CnsError(f"Path {raw_path!r} escapes repository root {root}")
    cand = Path(clean)
    resolved = cand.resolve() if cand.is_absolute() else (root / cand).resolve()
    if not resolved.is_relative_to(root):
        raise epic_mod.CnsError(f"Path {raw_path!r} resolves outside repository root {root}")
    return resolved


def resolve_eval_script(eval_cmd: str, repo_root: Path, epic_root: Path | None = None) -> Path | None:
    """Extract and safely resolve the script path from ``eval_cmd`` inside ``repo_root``."""
    raw = str(eval_cmd or "").strip()
    if not raw:
        return None
    try:
        tokens = shlex.split(raw)
    except ValueError as exc:
        raise epic_mod.CnsError(f"invalid eval_cmd syntax: {exc}") from exc
    if not tokens:
        return None
    root = repo_root.resolve()
    ep_root = epic_root.resolve() if epic_root is not None else root

    for idx, tok in enumerate(tokens):
        if _ENV_ASSIGN_RE.fullmatch(tok):
            raise epic_mod.CnsError(f"Environment variable override {tok!r} is forbidden in eval_cmd")
        base_name = Path(tok).name
        if base_name == "env":
            raise epic_mod.CnsError("env wrapper is forbidden in eval_cmd")
        if tok in ("-c", "-m", "--command", "--module") or _INLINE_EXEC_FLAG_RE.fullmatch(tok):
            raise epic_mod.CnsError(f"Inline interpreter flag {tok!r} is forbidden in eval_cmd")
        if tok.startswith("-"):
            continue
        if idx == 0 and base_name in _INTERPRETERS:
            continue
        looks_like_script = Path(tok).suffix.lower() in _SCRIPT_EXTS or "/" in tok or "\\" in tok
        for base in (root, ep_root):
            try:
                resolved = _safe_resolve_under_root(base, tok)
            except epic_mod.CnsError:
                if looks_like_script:
                    raise
                continue
            if not resolved.is_relative_to(root):
                raise epic_mod.CnsError(f"Eval script {tok!r} escapes repository root {root}")
            if resolved.is_file():
                return resolved
        if looks_like_script:
            return _safe_resolve_under_root(root, tok)
    return None


def compute_file_sha256(path: Path) -> str:
    """Return lowercase SHA-256 hex digest of ``path``."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_locked_oracle(card_meta: dict[str, Any], repo_root: Path, epic_root: Path | None = None) -> tuple[Path | None, str | None, str | None]:
    """Verify ``eval_script_sha256`` against the resolved ``eval_cmd`` script.

    Returns ``(script_path, actual_sha256, error_message)``.
    """
    eval_cmd = str(card_meta.get("eval_cmd") or "").strip()
    pinned_sha = str(card_meta.get("eval_script_sha256") or "").strip()
    oracle_type = str(card_meta.get("oracle_type") or "").strip()
    strict_locked = bool(pinned_sha or oracle_type)
    if pinned_sha and not _SHA256_RE.fullmatch(pinned_sha):
        return None, None, f"eval_script_sha256 {pinned_sha!r} must be a 64-character hex digest"

    try:
        script_path = resolve_eval_script(eval_cmd, repo_root, epic_root)
    except epic_mod.CnsError as exc:
        return None, None, str(exc)

    if script_path is None:
        if pinned_sha:
            return None, None, "eval_script_sha256 is pinned, but no readable script path was found in eval_cmd"
        if eval_cmd and strict_locked:
            return None, None, "locked oracle requires eval_cmd to resolve to a repo-contained script file"
        return None, None, None

    if not script_path.is_file():
        return script_path, None, f"eval script does not exist: {script_path.relative_to(repo_root.resolve()).as_posix()}"

    actual_sha = compute_file_sha256(script_path)
    if pinned_sha and actual_sha != pinned_sha.lower():
        return (
            script_path,
            actual_sha,
            f"eval_script_sha256 mismatch for {script_path.name}: expected {pinned_sha.lower()}, got {actual_sha} (oracle tampered or stale)",
        )
    return script_path, actual_sha, None


def _paths_overlap(a: Path, b: Path) -> bool:
    ra = a.resolve()
    rb = b.resolve()
    return ra == rb or ra.is_relative_to(rb) or rb.is_relative_to(ra)


def _check_editable_vs_oracle(editable_paths: list[str], script_path: Path | None, repo_root: Path) -> str | None:
    root = repo_root.resolve()
    resolved_edits: list[Path] = []
    for raw in editable_paths:
        try:
            resolved_edits.append(_safe_resolve_under_root(root, raw))
        except epic_mod.CnsError as exc:
            return str(exc)
    if script_path is not None:
        for ep in resolved_edits:
            if _paths_overlap(ep, script_path):
                return (
                    f"editable_paths entry {ep.relative_to(root).as_posix()!r} overlaps locked eval script "
                    f"{script_path.relative_to(root).as_posix()!r}"
                )
    return None


def _finite_float(raw: Any) -> float | None:
    if raw is None or isinstance(raw, bool):
        return None
    try:
        val = float(raw)
    except (TypeError, ValueError):
        return None
    return val if math.isfinite(val) else None


def _strictly_improves(baseline: float, candidate: float, direction: str) -> bool:
    if not (math.isfinite(baseline) and math.isfinite(candidate)):
        return False
    if direction == "min":
        return candidate < baseline
    if direction == "max":
        return candidate > baseline
    return False


def _has_decision_override(card: Any, valid_decision_ids: set[str] | None = None) -> bool:
    for did in card.lst("decisions"):
        if _D_ID_RE.fullmatch(did):
            if valid_decision_ids is None or did in valid_decision_ids:
                return True
    return False


def _detect_goodhart_risk(card: Any, script_path: Path | None) -> str | None:
    fields_to_check = [
        str(card.meta.get("metric_name") or ""),
        str(card.meta.get("eval_cmd") or ""),
        str(getattr(card, "body", "") or ""),
    ]
    for txt in fields_to_check:
        m = _GOODHART_RE.search(txt)
        if m:
            return m.group(0)
    if script_path is not None and script_path.is_file():
        try:
            if script_path.stat().st_size <= 1_000_000:
                m = _GOODHART_RE.search(script_path.read_text(encoding="utf-8", errors="replace"))
                if m:
                    return m.group(0)
        except OSError:
            pass
    return None


def ledger_path_for_epic(epic: Any) -> Path:
    """Return ``<epic>/_eos/experiments/ledger.jsonl``."""
    return Path(epic.eos) / "experiments" / "ledger.jsonl"


def read_ledger(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Load JSONL entries from ``ledger.jsonl``, returning ``(entries, errors)``."""
    if not path.is_file():
        return [], []
    entries: list[dict[str, Any]] = []
    errors: list[str] = []
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name}:{lineno}: invalid JSON ({exc})")
            continue
        if not isinstance(obj, dict):
            errors.append(f"{path.name}:{lineno}: ledger entry must be a JSON object")
            continue
        entries.append(obj)
    return entries, errors


def append_ledger_entry(path: Path, entry: dict[str, Any]) -> None:
    """Atomically append a single JSON line to ``_eos/experiments/ledger.jsonl``."""
    if path.is_symlink() or path.parent.is_symlink():
        raise epic_mod.CnsError(f"Refusing symlinked experiment ledger path: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    line = (json.dumps(entry, sort_keys=True) + "\n").encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags, 0o644)
    try:
        os.write(fd, line)
        try:
            os.fsync(fd)
        except OSError:
            pass
    finally:
        os.close(fd)


def validate(epic: Any, cards: dict[str, Any], rep: Any) -> None:
    """Validate experiment cards, oracle integrity, keep/beam rules, and ledger JSONL."""
    repo_root = (epic.repo_root or epic.root).resolve()
    epic_root = Path(epic.root).resolve()

    valid_decisions: set[str] | None = None
    try:
        decs, _ = epic_mod.load_decisions(epic)
        valid_decisions = {d.id for d in decs}
    except Exception:
        valid_decisions = None

    lpath = ledger_path_for_epic(epic)
    if lpath.is_file():
        _entries, lerrs = read_ledger(lpath)
        rep.errors.extend(f"experiments: {e}" for e in lerrs)

    by_wave: dict[int, list[Any]] = {}

    for card in cards.values():
        if getattr(card, "error", None) or not _is_exp_card(card):
            continue
        meta = card.meta
        timeout_sec = meta.get("timeout_sec")
        if timeout_sec is not None and (isinstance(timeout_sec, bool) or not isinstance(timeout_sec, int) or timeout_sec <= 0):
            rep.errors.append(f"experiments: {card.id}: timeout_sec must be a positive integer")
        beam_width = meta.get("beam_width")
        if beam_width is not None and (isinstance(beam_width, bool) or not isinstance(beam_width, int) or beam_width <= 0):
            rep.errors.append(f"experiments: {card.id}: beam_width must be a positive integer")

        parent_exp = str(meta.get("parent_exp") or "").strip()
        if parent_exp and "/" not in parent_exp and parent_exp not in cards:
            rep.errors.append(f"experiments: {card.id}: parent_exp {parent_exp!r} does not exist in {epic.name}")

        base_sha = str(meta.get("baseline_sha") or "").strip()
        if base_sha and not _GIT_SHA_RE.fullmatch(base_sha):
            rep.errors.append(f"experiments: {card.id}: baseline_sha {base_sha!r} must be a 7-40 character hex commit SHA")

        if meta.get("platform") is not None:
            try:
                normalize_platform(meta.get("platform"))
            except epic_mod.CnsError as exc:
                rep.errors.append(f"experiments: {card.id}: {exc}")

        script_path, _actual_sha, oracle_err = verify_locked_oracle(meta, repo_root, epic_root)
        if oracle_err:
            rep.errors.append(f"experiments: {card.id}: {oracle_err}")
        elif str(meta.get("eval_cmd") or "").strip() and script_path is not None and not str(meta.get("eval_script_sha256") or "").strip():
            rep.warnings.append(
                f"experiments: {card.id}: eval_cmd script {script_path.name} has no pinned eval_script_sha256; "
                "pin SHA-256 to prevent oracle tampering"
            )

        editable = card.lst("editable_paths")
        if editable:
            overlap_err = _check_editable_vs_oracle(editable, script_path, repo_root)
            if overlap_err:
                rep.errors.append(f"experiments: {card.id}: {overlap_err}")

        gh_hit = _detect_goodhart_risk(card, script_path)
        if gh_hit:
            rep.warnings.append(
                f"experiments: {card.id}: subjective/LLM-as-judge signal ({gh_hit!r}) risks Goodhart hacking; "
                "use a deterministic mechanical, benchmark, or proof_kernel oracle"
            )

        decision = str(meta.get("keep_decision") or "").strip()
        strategy = str(meta.get("strategy") or "").strip()
        if decision == "beam_keep" and strategy == "greedy":
            rep.errors.append(f"experiments: {card.id}: keep_decision 'beam_keep' is invalid when strategy is 'greedy'")

        if decision == "keep" and not _has_decision_override(card, valid_decisions):
            bval = meta.get("baseline_value")
            cval = meta.get("candidate_value")
            direction = str(meta.get("metric_direction") or "").strip()
            if direction not in ("min", "max"):
                rep.errors.append(
                    f"experiments: {card.id}: keep_decision 'keep' requires metric_direction ('min' or 'max') unless overridden by a D-* decision"
                )
            elif bval is None or cval is None or isinstance(bval, bool) or isinstance(cval, bool):
                rep.errors.append(
                    f"experiments: {card.id}: keep_decision 'keep' requires numeric baseline_value and candidate_value unless overridden by a D-* decision"
                )
            elif not _strictly_improves(float(bval), float(cval), direction):
                rep.errors.append(
                    f"experiments: {card.id}: keep_decision 'keep' requires candidate_value ({cval}) to strictly improve over "
                    f"baseline_value ({bval}) for metric_direction={direction!r} (or cite an explicit D-* override decision)"
                )

        wave = meta.get("wave")
        if isinstance(wave, int) and not isinstance(wave, bool):
            by_wave.setdefault(wave, []).append(card)

    for wave_num, wave_cards in sorted(by_wave.items()):
        strategies = {str(c.meta.get("strategy") or "").strip() for c in wave_cards if c.meta.get("strategy")}
        keeps = [c for c in wave_cards if c.meta.get("keep_decision") == "keep"]
        beam_keeps = [c for c in wave_cards if c.meta.get("keep_decision") == "beam_keep"]

        if len(strategies) > 1:
            rep.warnings.append(f"experiments: wave {wave_num} mixes strategies {sorted(strategies)}")

        # Greedy constraint: at most 1 keep per wave when using greedy (or no beam strategy).
        if ("greedy" in strategies or not strategies or keeps) and len(keeps) > 1:
            rep.errors.append(
                f"experiments: wave {wave_num} has {len(keeps)} 'keep' cards ({', '.join(c.id for c in keeps)}); "
                "greedy mode allows at most 1 keep per wave"
            )

        if beam_keeps or "beam" in strategies:
            widths = [
                int(c.meta["beam_width"])
                for c in wave_cards
                if isinstance(c.meta.get("beam_width"), int) and not isinstance(c.meta.get("beam_width"), bool) and int(c.meta["beam_width"]) > 0
            ]
            eff_width = min(widths) if widths else 3
            if len(beam_keeps) > eff_width:
                rep.errors.append(
                    f"experiments: wave {wave_num} has {len(beam_keeps)} 'beam_keep' cards exceeding beam_width={eff_width}"
                )


def _git_head_sha(repo_root: Path) -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except OSError:
        pass
    return ""


def current_git_branch(repo_root: Path) -> str:
    try:
        res = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except OSError:
        pass
    return ""


def is_protected_checkout(repo_root: Path) -> tuple[bool, str]:
    """Return ``(True, branch)`` if ``repo_root`` is on ``main``/``master``/detached HEAD."""
    branch = current_git_branch(repo_root)
    if not branch or branch in ("main", "master", "HEAD"):
        return True, branch or "none"
    return False, branch


def snapshot_editable_paths(repo_root: Path, editable_paths: list[str]) -> dict[str, bytes | None]:
    """Capture exact file bytes for declared ``editable_paths`` before evaluating a candidate."""
    root = repo_root.resolve()
    snap: dict[str, bytes | None] = {}
    for raw in editable_paths:
        resolved = _safe_resolve_under_root(root, raw)
        rel = resolved.relative_to(root).as_posix()
        if resolved.is_file():
            snap[rel] = resolved.read_bytes()
        elif not resolved.exists():
            snap[rel] = None
        else:
            raise epic_mod.CnsError(f"editable_paths entry {raw!r} must be a file path, not a directory")
    return snap


def restore_editable_paths(repo_root: Path, snapshot: dict[str, bytes | None]) -> list[str]:
    """Non-destructively restore declared ``editable_paths`` from an in-memory snapshot (no ``git reset --hard``)."""
    root = repo_root.resolve()
    restored: list[str] = []
    for rel, content in sorted(snapshot.items()):
        target = _safe_resolve_under_root(root, rel)
        if content is None:
            # Never autonomously delete existing files; only restore original byte contents if file existed.
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        epic_mod.atomic_write_bytes(target, content) if hasattr(epic_mod, "atomic_write_bytes") else target.write_bytes(content)
        restored.append(rel)
    return restored


def safe_discard_restore(
    repo_root: Path,
    editable_paths: list[str],
    *,
    baseline_sha: str | None = None,
    snapshot: dict[str, bytes | None] | None = None,
) -> dict[str, Any]:
    """Restore discarded candidate changes safely without ever running ``git reset --hard``.

    On protected checkouts (``main``/``master``/detached ``HEAD``), refuses ``git checkout``
    and only restores declared ``editable_paths`` from the pre-eval in-memory snapshot.
    On non-protected experiment branches/worktrees, restores declared ``editable_paths`` via
    targeted ``git checkout <baseline_sha> -- <path>`` when ``baseline_sha`` is valid
    (7-40 hex chars), falling back to ``snapshot``.
    """
    root = repo_root.resolve()
    protected, branch = is_protected_checkout(root)
    ref = (baseline_sha or "").strip()
    if ref and not _GIT_SHA_RE.fullmatch(ref):
        raise epic_mod.CnsError(f"Invalid baseline_sha {ref!r}; expected 7-40 hex commit SHA")

    if ref and protected and snapshot is None:
        raise epic_mod.CnsError(
            f"Refusing git checkout on protected checkout ({branch!r}); "
            "run experiments in a disposable exp/* branch/worktree or pass an in-memory snapshot"
        )

    if ref and not protected:
        restored: list[str] = []
        missing_in_git: dict[str, bytes | None] = {}
        for raw in editable_paths:
            target = _safe_resolve_under_root(root, raw)
            rel = target.relative_to(root).as_posix()
            proc = subprocess.run(
                ["git", "-C", str(root), "checkout", ref, "--", rel],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode == 0:
                restored.append(rel)
            elif snapshot is not None and rel in snapshot:
                missing_in_git[rel] = snapshot[rel]
        if missing_in_git:
            restored.extend(restore_editable_paths(root, missing_in_git))
        if restored:
            return {
                "method": "git_path_checkout",
                "ref": ref,
                "branch": branch,
                "protected_checkout": protected,
                "restored_paths": restored,
            }

    if snapshot is not None:
        restored = restore_editable_paths(root, snapshot)
        return {"method": "snapshot_restore", "branch": branch, "protected_checkout": protected, "restored_paths": restored}

    return {"method": "noop", "branch": branch, "protected_checkout": protected, "restored_paths": []}


def _parse_metric_stdout(stdout: str, metric_name: str) -> float:
    text = (stdout or "").strip()
    if not text:
        raise epic_mod.CnsError("eval_cmd produced empty stdout; expected JSON or numeric metric output")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    for cand in (text, lines[-1]):
        if cand.startswith("{"):
            try:
                obj = json.loads(cand)
            except json.JSONDecodeError:
                obj = None
            if isinstance(obj, dict):
                for key in (metric_name, "metric", "value", "score"):
                    if key and key in obj and not isinstance(obj[key], bool) and isinstance(obj[key], (int, float)):
                        val = float(obj[key])
                        if math.isfinite(val):
                            return val
    # Match exact metric_name across summary lines (e.g. Karpathy autoresearch `val_bpb:          0.997900`).
    clean_metric = str(metric_name or "").strip()
    if clean_metric:
        metric_pat = re.compile(rf"^{re.escape(clean_metric)}\s*[:=]\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)$")
        for ln in reversed(lines):
            m_exact = metric_pat.match(ln)
            if m_exact:
                val = float(m_exact.group(1))
                if math.isfinite(val):
                    return val
    last = lines[-1]
    m_kv = re.search(r"([A-Za-z0-9_.-]+)\s*[:=]\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)$", last)
    if m_kv:
        val = float(m_kv.group(2))
        if math.isfinite(val):
            return val
    m_num = re.fullmatch(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", last)
    if m_num:
        val = float(last)
        if math.isfinite(val):
            return val
    raise epic_mod.CnsError(f"Could not parse numeric metric {metric_name!r} from eval_cmd output: {last!r}")


def _run_eval_cmd(eval_cmd: str, repo_root: Path, timeout_sec: int, metric_name: str) -> tuple[float | None, float, str | None]:
    try:
        argv = shlex.split(eval_cmd)
    except ValueError as exc:
        return None, 0.0, f"invalid eval_cmd syntax: {exc}"
    if not argv:
        return None, 0.0, "empty eval_cmd"
    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            argv,
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, round(time.monotonic() - t0, 4), f"eval_cmd timed out after {timeout_sec}s"
    except OSError as exc:
        return None, round(time.monotonic() - t0, 4), f"failed to execute eval_cmd: {exc}"
    elapsed = round(time.monotonic() - t0, 4)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()[-1:] or [""]
        return None, elapsed, f"eval_cmd exited {proc.returncode}: {detail[0]}"
    try:
        val = _parse_metric_stdout(proc.stdout, metric_name)
    except epic_mod.CnsError as exc:
        return None, elapsed, str(exc)
    return val, elapsed, None


def _format_exp_fm_value(val: Any) -> str:
    return epic_mod._format_fm_value(val)


def _enforce_eval_cmd_trust_gate(
    card: Any,
    repo_root: Path,
    epic: Any,
    *,
    eval_cmd: str,
    editable_paths: list[str],
    accept_remote_card: bool = False,
) -> None:
    """Enforce zero-trust sandbox + peer-card approval gates before running ``eval_cmd`` in ``multi_user`` mode."""
    repo_cfg = epic_mod._effective_repo_config(repo_root)
    if not cns_config.is_multi_user_mode(repo_cfg):
        return

    team_cfg = cns_config.load_team_config(repo_cfg)
    local_identity = cns_config.resolve_local_identity(repo_root, repo_cfg)
    local_uid = str(local_identity.get("uid") or "").strip()
    local_handle = str(local_identity.get("handle") or "").strip()
    trust_pol = cns_trust.load_local_trust_policy(repo_root)
    joined_mu = trust_pol.get("joined_multi_user") is True
    strict_authorship = joined_mu or bool(team_cfg.get("require_signed_board"))
    eff_actor = local_handle or local_uid or str(card.opt("agent") or "").strip()

    sandbox_req = cns_trust.is_sandbox_required_for_actor(
        repo_root,
        team_cfg=team_cfg,
        actor_handle=eff_actor,
    )
    is_sandboxed_now = bool(cns_trust.detect_sandbox_environment()["is_sandboxed"])
    if sandbox_req:
        gate_actor_class = "joiner_default"
    elif joined_mu or trust_pol.get("require_sandbox") is True:
        gate_actor_class = "joiner_opted_out"
    else:
        gate_actor_class = "leader"

    if (
        cns_trust.evaluate_zero_trust_claim_gate(
            gate_actor_class,
            is_sandboxed_now,
            "local_author",
            "normal",
            False,
            "within_quota",
        )
        == "deny_sandbox_required"
    ):
        raise cns_trust.SandboxRequiredError(repo_root, handle=eff_actor)

    card_uid = f"{epic.name}/{card.id}"
    canonical_sha = cns_security.canonical_card_execution_hash(card.meta, card.body)
    has_basic_approval = cns_security.is_card_approved(
        repo_root,
        card_uid,
        canonical_sha,
        actor_uid=local_uid,
    )

    local_git_email = cns_config._read_git_email(repo_root)
    raw_author = (card.opt("created_by") or "").strip()
    is_local_author = False
    if not strict_authorship:
        if raw_author and epic_mod._author_matches_local(
            raw_author,
            local_identity,
            team_cfg,
            local_git_email=local_git_email,
        ):
            is_local_author = True
        elif not has_basic_approval:
            if not raw_author:
                raw_author = epic_mod._git_card_author(repo_root, Path(card.path))
            is_local_author = epic_mod._author_matches_local(
                raw_author,
                local_identity,
                team_cfg,
                local_git_email=local_git_email,
            )

    if is_local_author:
        return

    safety_meta = dict(card.meta)
    combined_paths = list(card.lst("owns_paths"))
    for ep_p in editable_paths:
        if ep_p not in combined_paths:
            combined_paths.append(ep_p)
    if combined_paths:
        safety_meta["owns_paths"] = combined_paths
    safety_body = f"{card.body}\n{eval_cmd}".strip()
    protected_hits, risk_hits = cns_trust.check_peer_card_safety(
        safety_meta,
        safety_body,
        protected_paths=cns_config.get_protected_paths(repo_cfg),
    )
    has_danger = bool(protected_hits or risk_hits)
    has_full_approval = bool(has_basic_approval) and (
        not has_danger
        or cns_security.is_card_approved(
            repo_root,
            card_uid,
            canonical_sha,
            actor_uid=local_uid,
            require_protected_approval=bool(protected_hits),
            require_high_risk_approval=bool(risk_hits),
        )
    )
    gate_decision = cns_trust.evaluate_zero_trust_claim_gate(
        gate_actor_class,
        is_sandboxed_now,
        (
            "peer_full_approved"
            if has_full_approval
            else "peer_basic_approved"
            if has_basic_approval
            else "peer_unapproved"
        ),
        "dangerous" if has_danger else "normal",
        bool(accept_remote_card),
        "within_quota",
    )
    if gate_decision == "deny_dangerous_card":
        raise cns_trust.DangerousCardError(
            card_uid,
            protected_hits=protected_hits,
            risk_hits=risk_hits,
            epic_hint=epic.display(epic.root),
            card_id=card.id,
        )
    if gate_decision == "deny_consent_required":
        display_author = raw_author
        if "@" in raw_author and team_cfg.get("members"):
            matched = cns_config.find_team_member(team_cfg, email=raw_author)
            if matched is not None and matched.get("handle"):
                display_author = str(matched["handle"])
        existing_approvals = cns_security.load_local_approvals(repo_root).get("approvals") or {}
        if accept_remote_card and gate_actor_class in ("joiner_default", "joiner_opted_out"):
            reason = (
                "--accept-remote-card is disabled for joined multi-user collaborators; "
                f"approve each peer card explicitly via `eos trust approve {card.id}`"
            )
        else:
            reason = (
                "execution payload changed since approval"
                if card_uid in existing_approvals
                else "peer-authored card requires local approval"
            )
        raise cns_security.ConsentRequiredError(
            card.id,
            card_uid=card_uid,
            canonical_sha=canonical_sha,
            author=display_author,
            epic_hint=epic.display(epic.root),
            reason=reason,
        )


def _mutate_exp_card_unlocked(
    ep: Any,
    card_id: str,
    updates: dict[str, Any],
    history_note: str,
) -> Path:
    """Update experiment card front-matter (formatting floats unquoted) and append History under epic_lock."""
    path = ep.work / f"{card_id}.md"
    if not path.is_file():
        raise epic_mod.CnsError(f"no card {card_id} at {ep.display(path)}")
    card = epic_mod.parse_card(path)
    if card.error:
        raise epic_mod.CnsError(f"{path.name}: {card.error}")

    stamp = epic_mod.now_et()
    text = path.read_text(encoding="utf-8")
    _fm, _b, fm_lines = epic_mod.split_front_matter(text)
    lines = text.split("\n")
    fm_block = list(lines[1 : fm_lines - 1])

    def _set_or_remove(key: str, val: Any) -> None:
        nonlocal fm_block
        idx = next((i for i, l in enumerate(fm_block) if re.match(rf"^{re.escape(key)}:", l)), None)
        if val is None:
            if idx is not None:
                fm_block.pop(idx)
            return
        rendered_line = f"{key}: {_format_exp_fm_value(val)}"
        if idx is not None:
            fm_block[idx] = rendered_line
        else:
            ins = next((i for i, l in enumerate(fm_block) if l.startswith("updated:")), len(fm_block))
            fm_block.insert(ins, rendered_line)

    for k, v in updates.items():
        _set_or_remove(k, v)
    _set_or_remove("updated", stamp.strftime("%Y-%m-%d %H:%M"))

    lines = ["---", *fm_block, "---", *lines[fm_lines:]]
    new_fm_lines = len(fm_block) + 2
    entry = f"- {stamp.strftime('%Y-%m-%d %H:%M ET')} — {history_note.strip()}"
    hist = next((i for i in range(new_fm_lines, len(lines)) if re.match(r"^##\s+History\s*$", lines[i], re.IGNORECASE)), None)
    if hist is None:
        while lines and not lines[-1].strip():
            lines.pop()
        lines += ["", "## History", "", entry, ""]
    else:
        end = next((i for i in range(hist + 1, len(lines)) if re.match(r"^#{1,2}\s", lines[i])), len(lines))
        last = end - 1
        while last > hist and not lines[last].strip():
            last -= 1
        insert_at = last + 1
        lines[insert_at:insert_at] = [entry] if last > hist else ["", entry]
    epic_mod.atomic_write_text(path, "\n".join(lines), encoding="utf-8")
    return path


def evaluate_wave(
    epic_path: str | Path,
    *,
    wave: int,
    strategy: str | None = None,
    beam_width: int = 3,
    restore_discard: bool = False,
    accept_remote_card: bool = False,
    platform: str | None = None,
) -> dict[str, Any]:
    """Evaluate all ``EXP-*`` cards in ``wave``, apply greedy/beam selection, and append to ``ledger.jsonl``."""
    if beam_width < 1:
        raise epic_mod.CnsError("--beam-width must be >= 1")
    cli_platform = normalize_platform(platform)
    ep = epic_mod.load_epic(epic_path)
    repo_root = (ep.repo_root or ep.root).resolve()
    epic_root = Path(ep.root).resolve()
    cards, load_errs = epic_mod.load_cards(ep)
    if load_errs:
        raise epic_mod.CnsError("; ".join(load_errs))

    wave_cards = [
        c for c in cards.values()
        if not c.error and _is_exp_card(c) and c.meta.get("wave") == wave
    ]
    if not wave_cards:
        raise epic_mod.CnsError(f"No EXP-* cards found in {ep.name} for wave={wave}")

    wave_metrics = {str(c.meta.get("metric_name") or "metric").strip() for c in wave_cards}
    if len(wave_metrics) > 1:
        raise epic_mod.CnsError(
            f"wave {wave} mixes metric_name values {sorted(wave_metrics)}; all cards in a wave must share one metric_name"
        )
    wave_dirs = {str(c.meta.get("metric_direction") or "min").strip() for c in wave_cards}
    if len(wave_dirs) > 1:
        raise epic_mod.CnsError(
            f"wave {wave} mixes metric_direction values {sorted(wave_dirs)}; all cards in a wave must share one metric_direction"
        )

    eff_strategy = (strategy or "").strip().lower()
    if not eff_strategy:
        card_strats = [str(c.meta.get("strategy") or "").strip().lower() for c in wave_cards if c.meta.get("strategy")]
        eff_strategy = card_strats[0] if card_strats else "greedy"
    if eff_strategy not in ("greedy", "beam"):
        raise epic_mod.CnsError(f"Unsupported strategy {eff_strategy!r}; use 'greedy' or 'beam'")

    eval_results: list[dict[str, Any]] = []
    commit_sha = _git_head_sha(repo_root)
    lpath = ledger_path_for_epic(ep)

    pre_wave_snapshot: dict[str, bytes | None] = {}
    if restore_discard:
        all_editable: list[str] = []
        for c in wave_cards:
            for p in c.lst("editable_paths"):
                if p not in all_editable:
                    all_editable.append(p)
        if all_editable:
            pre_wave_snapshot = snapshot_editable_paths(repo_root, all_editable)

    for c in wave_cards:
        meta = c.meta
        metric_name = str(meta.get("metric_name") or "metric").strip()
        direction = str(meta.get("metric_direction") or "min").strip()
        if direction not in ("min", "max"):
            raise epic_mod.CnsError(f"{c.id}: metric_direction must be 'min' or 'max' (got {direction!r})")
        card_base_sha = str(meta.get("baseline_sha") or "").strip()
        if card_base_sha and not _GIT_SHA_RE.fullmatch(card_base_sha):
            raise epic_mod.CnsError(f"{c.id}: invalid baseline_sha {card_base_sha!r}; expected 7-40 hex commit SHA")
        editable = c.lst("editable_paths")
        script_path, oracle_sha, oracle_err = verify_locked_oracle(meta, repo_root, epic_root)
        if oracle_err:
            raise epic_mod.CnsError(f"{c.id}: {oracle_err}")
        overlap_err = _check_editable_vs_oracle(editable, script_path, repo_root)
        if overlap_err:
            raise epic_mod.CnsError(f"{c.id}: {overlap_err}")

        bval_raw = meta.get("baseline_value")
        baseline_val = float(bval_raw) if bval_raw is not None and not isinstance(bval_raw, bool) else None
        if baseline_val is not None and not math.isfinite(baseline_val):
            raise epic_mod.CnsError(f"{c.id}: non-finite baseline_value {baseline_val!r}")
        cval_raw = meta.get("candidate_value")
        cand_val = float(cval_raw) if cval_raw is not None and not isinstance(cval_raw, bool) else None
        if cand_val is not None and not math.isfinite(cand_val):
            raise epic_mod.CnsError(f"{c.id}: non-finite candidate_value {cand_val!r}")
        card_platform = normalize_platform(meta.get("platform"))
        eff_platform = card_platform or cli_platform
        eval_cmd = str(meta.get("eval_cmd") or "").strip()
        timeout_sec = int(meta.get("timeout_sec") or 120)

        card_snapshot: dict[str, bytes | None] | None = None
        if restore_discard and editable:
            card_rels = {
                _safe_resolve_under_root(repo_root, p).relative_to(repo_root).as_posix()
                for p in editable
            }
            card_snapshot = {k: v for k, v in pre_wave_snapshot.items() if k in card_rels}
        wall_sec = 0.0
        run_err: str | None = None

        if eval_cmd and (meta.get("keep_decision") in (None, "pending") or cand_val is None):
            _enforce_eval_cmd_trust_gate(
                c,
                repo_root,
                ep,
                eval_cmd=eval_cmd,
                editable_paths=editable,
                accept_remote_card=accept_remote_card,
            )
            cand_val, wall_sec, run_err = _run_eval_cmd(eval_cmd, repo_root, timeout_sec, metric_name)

        delta: float | None = None
        if cand_val is not None and baseline_val is not None:
            delta = round(cand_val - baseline_val, 8)

        eval_results.append(
            {
                "card": c,
                "card_id": c.id,
                "metric_name": metric_name,
                "metric_direction": direction,
                "baseline_value": baseline_val,
                "candidate_value": cand_val,
                "delta": delta,
                "wall_time_sec": wall_sec,
                "oracle_type": str(meta.get("oracle_type") or "mechanical"),
                "oracle_sha256": oracle_sha or str(meta.get("eval_script_sha256") or ""),
                "baseline_sha": card_base_sha or commit_sha,
                "commit_sha": commit_sha,
                "editable_paths": editable,
                "parent_exp": str(meta.get("parent_exp") or ""),
                "platform": eff_platform,
                "card_had_platform": bool(card_platform),
                "snapshot": card_snapshot,
                "error": run_err,
            }
        )

    # Rank valid candidates according to metric_direction
    valid_rows = [r for r in eval_results if r["error"] is None and r["candidate_value"] is not None]
    direction0 = eval_results[0]["metric_direction"]
    valid_rows.sort(
        key=lambda r: (
            r["candidate_value"] if direction0 == "min" else -r["candidate_value"],
            epic_mod.natural_key(r["card_id"]),
        )
    )

    decisions_by_id: dict[str, str] = {}
    if eff_strategy == "greedy":
        improving = [
            r for r in valid_rows
            if r["baseline_value"] is not None and _strictly_improves(r["baseline_value"], r["candidate_value"], r["metric_direction"])
        ]
        winner_id = improving[0]["card_id"] if improving else None
        for r in eval_results:
            decisions_by_id[r["card_id"]] = "keep" if r["card_id"] == winner_id else "discard"
    else:
        # Beam mode: retain top-k distinct candidates even across non-monotonic steps.
        kept_ids: set[str] = set()
        seen_sigs: set[tuple[float, tuple[str, ...]]] = set()
        for r in valid_rows:
            if len(kept_ids) >= beam_width:
                break
            sig = (round(float(r["candidate_value"]), 12), tuple(sorted(r["editable_paths"])))
            if sig in seen_sigs:
                continue
            seen_sigs.add(sig)
            kept_ids.add(r["card_id"])
        for r in eval_results:
            decisions_by_id[r["card_id"]] = "beam_keep" if r["card_id"] in kept_ids else "discard"

    winning_paths: list[Path] = []
    for r in eval_results:
        if decisions_by_id.get(r["card_id"]) in ("keep", "beam_keep"):
            for raw_p in r["editable_paths"]:
                winning_paths.append(_safe_resolve_under_root(repo_root, raw_p))

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out_rows: list[dict[str, Any]] = []
    with epic_mod.epic_lock(ep):
        for r in eval_results:
            cid = r["card_id"]
            dec = decisions_by_id[cid]
            updates: dict[str, Any] = {
                "strategy": eff_strategy,
                "keep_decision": dec,
                "status": "done",
                "agent": None,
                "claimed_at": None,
                "owner_pid": None,
            }
            if eff_strategy == "beam":
                updates["beam_width"] = beam_width
            if r["candidate_value"] is not None:
                updates["candidate_value"] = r["candidate_value"]
            if r["oracle_sha256"] and not r["card"].meta.get("eval_script_sha256"):
                updates["eval_script_sha256"] = r["oracle_sha256"]
            if cli_platform and not r["card_had_platform"]:
                updates["platform"] = cli_platform

            note = (
                f"wave {wave} ({eff_strategy}): {r['metric_name']}={r['candidate_value']} "
                f"(baseline={r['baseline_value']}, delta={r['delta']}) -> {dec}"
            )
            if r["error"]:
                note += f" [error: {r['error']}]"
            _mutate_exp_card_unlocked(ep, cid, updates, note)

            restored_info = None
            if restore_discard and dec == "discard" and r["editable_paths"]:
                safe_paths: list[str] = []
                safe_rels: set[str] = set()
                for raw_p in r["editable_paths"]:
                    resolved_p = _safe_resolve_under_root(repo_root, raw_p)
                    if any(_paths_overlap(resolved_p, wp) for wp in winning_paths):
                        continue
                    safe_paths.append(raw_p)
                    safe_rels.add(resolved_p.relative_to(repo_root).as_posix())
                if safe_paths:
                    filtered_snap = (
                        {k: v for k, v in r["snapshot"].items() if k in safe_rels}
                        if r["snapshot"] is not None
                        else None
                    )
                    restored_info = safe_discard_restore(
                        repo_root,
                        safe_paths,
                        baseline_sha=r["baseline_sha"] or None,
                        snapshot=filtered_snap,
                    )
                else:
                    restored_info = {"method": "skipped_winner_overlap", "restored_paths": []}

            ledger_rec: dict[str, Any] = {
                "timestamp": ts,
                "epic": ep.name,
                "card_id": cid,
                "wave": wave,
                "strategy": eff_strategy,
                "beam_width": beam_width if eff_strategy == "beam" else None,
                "metric_name": r["metric_name"],
                "metric_direction": r["metric_direction"],
                "oracle_type": r["oracle_type"],
                "oracle_sha256": r["oracle_sha256"],
                "baseline_sha": r["baseline_sha"],
                "commit_sha": r["commit_sha"],
                "baseline_value": r["baseline_value"],
                "candidate_value": r["candidate_value"],
                "delta": r["delta"],
                "wall_time_sec": r["wall_time_sec"],
                "keep_decision": dec,
                "parent_exp": r["parent_exp"],
                "platform": r["platform"],
                "editable_paths": r["editable_paths"],
                "params": {
                    "tags": r["card"].lst("tags"),
                    "timeout_sec": int(r["card"].meta.get("timeout_sec") or 120),
                },
                "error": r["error"],
            }
            append_ledger_entry(lpath, ledger_rec)
            if restored_info is not None:
                ledger_rec["discard_restore"] = restored_info
            out_rows.append(ledger_rec)

    return {
        "epic": ep.name,
        "wave": wave,
        "strategy": eff_strategy,
        "beam_width": beam_width if eff_strategy == "beam" else None,
        "ledger_path": str(lpath),
        "results": out_rows,
    }


def compare_experiments(epic_path: str | Path, exp_a: str, exp_b: str) -> dict[str, Any]:
    """Compare two ``EXP-*`` cards side by side."""
    ep = epic_mod.load_epic(epic_path)
    cards, load_errs = epic_mod.load_cards(ep)
    if load_errs:
        raise epic_mod.CnsError("; ".join(load_errs))
    for cid in (exp_a, exp_b):
        if cid not in cards:
            raise epic_mod.CnsError(f"Experiment card {cid!r} not found in {ep.name}")

    def _row(c: Any) -> dict[str, Any]:
        b = _finite_float(c.meta.get("baseline_value"))
        v = _finite_float(c.meta.get("candidate_value"))
        delta = (v - b) if (b is not None and v is not None) else None
        return {
            "id": c.id,
            "title": c.title,
            "status": c.status,
            "wave": c.meta.get("wave"),
            "strategy": c.meta.get("strategy"),
            "oracle_type": c.meta.get("oracle_type"),
            "metric_name": c.meta.get("metric_name"),
            "metric_direction": c.meta.get("metric_direction"),
            "baseline_value": b,
            "candidate_value": v,
            "delta": round(delta, 8) if delta is not None and math.isfinite(delta) else None,
            "keep_decision": c.meta.get("keep_decision"),
            "parent_exp": c.meta.get("parent_exp"),
            "platform": _safe_card_platform(c.meta.get("platform")),
        }

    row_a = _row(cards[exp_a])
    row_b = _row(cards[exp_b])
    winner = None
    direction = row_a.get("metric_direction") or row_b.get("metric_direction") or "min"
    va, vb = row_a.get("candidate_value"), row_b.get("candidate_value")
    if va is not None and vb is not None:
        if float(va) != float(vb):
            if direction == "min":
                winner = exp_a if float(va) < float(vb) else exp_b
            else:
                winner = exp_a if float(va) > float(vb) else exp_b
    plat_a = row_a.get("platform")
    plat_b = row_b.get("platform")
    platform_mismatch = bool(plat_a and plat_b and plat_a.lower() != plat_b.lower())
    warning = (
        f"Platform mismatch: {exp_a} ({plat_a}) vs {exp_b} ({plat_b}); "
        "fixed-wall-clock metrics are not directly comparable across hardware."
        if platform_mismatch
        else None
    )
    return {
        "epic": ep.name,
        "exp_a": row_a,
        "exp_b": row_b,
        "metric_direction": direction,
        "winner": winner,
        "platform_mismatch": platform_mismatch,
        "warning": warning,
    }


def _discover_epics(repo_root: Path, epic_path: str | Path | None = None) -> list[Any]:
    if epic_path is not None:
        return [epic_mod.load_epic(epic_path)]
    return epic_mod._iter_repo_epics_for_board(repo_root.resolve())


def build_leaderboard(
    repo_root: Path,
    *,
    epic_path: str | Path | None = None,
    wave: int | None = None,
    platform: str | None = None,
    exclude_private: bool = False,
) -> dict[str, Any]:
    """Return sorted leaderboard entries across one epic or the entire repository."""
    root = Path(repo_root).expanduser().resolve()
    platform_filter = normalize_platform(platform)
    platform_filter_key = platform_filter.lower() if platform_filter else None
    epics = _discover_epics(root, epic_path)
    policy = cns_privacy.load_privacy_policy(root) if exclude_private else {}
    configured_streams = cns_privacy._load_all_configured_streams(root) if exclude_private else []
    entries: list[dict[str, Any]] = []
    seen_platforms: dict[str, str] = {}
    ledger_count = 0
    for ep in epics:
        if exclude_private and cns_privacy.is_epic_in_private_stream(
            root, ep.root, policy=policy, configured_streams=configured_streams
        ):
            continue
        cards, _ = epic_mod.load_cards(ep)
        priv_card_ids: set[str] = set()
        if exclude_private:
            for c in cards.values():
                if not getattr(c, "error", None) and cns_privacy.card_matches_private_policy(
                    card_meta=c.meta, policy=policy, repo_root=root
                ):
                    priv_card_ids.add(c.id)
        card_plat_by_id: dict[str, str | None] = {}
        for c in cards.values():
            if c.error or not _is_exp_card(c):
                continue
            if exclude_private and c.id in priv_card_ids:
                continue
            if wave is not None and c.meta.get("wave") != wave:
                continue
            card_plat = _safe_card_platform(c.meta.get("platform"))
            card_plat_by_id[c.id] = card_plat
            if card_plat:
                seen_platforms.setdefault(card_plat.lower(), card_plat)
            if platform_filter_key is not None:
                if not card_plat or card_plat.lower() != platform_filter_key:
                    continue
            b = _finite_float(c.meta.get("baseline_value"))
            v = _finite_float(c.meta.get("candidate_value"))
            delta = (v - b) if (b is not None and v is not None) else None
            entries.append(
                {
                    "epic": ep.name,
                    "id": c.id,
                    "title": c.title,
                    "wave": c.meta.get("wave"),
                    "strategy": c.meta.get("strategy"),
                    "oracle_type": c.meta.get("oracle_type"),
                    "metric_name": c.meta.get("metric_name"),
                    "metric_direction": c.meta.get("metric_direction") or "min",
                    "baseline_value": b,
                    "candidate_value": v,
                    "delta": round(delta, 8) if delta is not None and math.isfinite(delta) else None,
                    "keep_decision": c.meta.get("keep_decision") or "pending",
                    "status": c.status,
                    "parent_exp": c.meta.get("parent_exp"),
                    "platform": card_plat,
                }
            )
        lpath = ledger_path_for_epic(ep)
        if lpath.is_file() and not lpath.is_symlink():
            lrows, _ = read_ledger(lpath)
            if exclude_private and priv_card_ids:
                lrows = [r for r in lrows if str(r.get("card_id") or "") not in priv_card_ids]
            for r in lrows:
                row_plat = _safe_card_platform(r.get("platform"))
                if row_plat:
                    seen_platforms.setdefault(row_plat.lower(), row_plat)
            if platform_filter_key is not None:
                filtered_lrows: list[dict[str, Any]] = []
                for r in lrows:
                    row_plat = _safe_card_platform(r.get("platform")) or card_plat_by_id.get(str(r.get("card_id") or ""))
                    if row_plat and row_plat.lower() == platform_filter_key:
                        filtered_lrows.append(r)
                lrows = filtered_lrows
            ledger_count += len(lrows)

    def _sort_key(row: dict[str, Any]) -> tuple[Any, ...]:
        val = _finite_float(row.get("candidate_value"))
        has_val = 0 if val is not None else 1
        direction = row.get("metric_direction") or "min"
        ranked = (val if direction == "min" else -val) if val is not None else 0.0
        return (has_val, ranked, row.get("epic", ""), epic_mod.natural_key(str(row.get("id", ""))))

    entries.sort(key=_sort_key)
    platforms_present = sorted(seen_platforms.values(), key=lambda s: (s.lower(), s))
    return {
        "total": len(entries),
        "ledger_runs": ledger_count,
        "platform_filter": platform_filter,
        "platforms_present": platforms_present,
        "entries": entries,
    }


def leaderboard(
    repo_root: Path | str | None = None,
    *,
    epic_path: str | Path | None = None,
    wave: int | None = None,
    platform: str | None = None,
    exclude_private: bool = False,
) -> dict[str, Any]:
    """Return sorted leaderboard entries across one epic or repository (alias for ``build_leaderboard``)."""
    if repo_root is None:
        if epic_path is None:
            raise epic_mod.CnsError("leaderboard() requires repo_root or epic_path")
        ep = epic_mod.load_epic(epic_path)
        resolved_root = (ep.repo_root or ep.root).resolve()
    else:
        resolved_root = Path(repo_root)
    return build_leaderboard(
        resolved_root,
        epic_path=epic_path,
        wave=wave,
        platform=platform,
        exclude_private=exclude_private,
    )


def site_snapshot(repo_root: Any, *, exclude_private: bool = False) -> dict[str, Any]:
    """Return strictly JSON-primitive Dashboard projection for ``snapshot['modules']['experiments']``."""
    root = Path(repo_root).expanduser().resolve()
    epics = _discover_epics(root, None)
    policy = cns_privacy.load_privacy_policy(root) if exclude_private else {}
    configured_streams = cns_privacy._load_all_configured_streams(root) if exclude_private else []
    lb = build_leaderboard(root, exclude_private=exclude_private)
    entries = lb["entries"]
    waves: dict[int, dict[str, Any]] = {}
    recent_ledger: list[dict[str, Any]] = []
    for ep in epics:
        if exclude_private and cns_privacy.is_epic_in_private_stream(
            root, ep.root, policy=policy, configured_streams=configured_streams
        ):
            continue
        priv_card_ids: set[str] = set()
        if exclude_private:
            try:
                cards, _ = epic_mod.load_cards(ep)
                priv_card_ids = {
                    c.id
                    for c in cards.values()
                    if not getattr(c, "error", None)
                    and cns_privacy.card_matches_private_policy(card_meta=c.meta, policy=policy, repo_root=root)
                }
            except Exception:
                priv_card_ids = set()
        lpath = ledger_path_for_epic(ep)
        if lpath.is_file() and not lpath.is_symlink():
            lrows, _ = read_ledger(lpath)
            if exclude_private and priv_card_ids:
                lrows = [r for r in lrows if str(r.get("card_id") or "") not in priv_card_ids]
            recent_ledger.extend(lrows)
    for e in entries:
        w = e.get("wave")
        if isinstance(w, int):
            bucket = waves.setdefault(w, {"wave": w, "total": 0, "keep": 0, "beam_keep": 0, "discard": 0, "pending": 0})
            bucket["total"] += 1
            kd = str(e.get("keep_decision") or "pending")
            if kd in bucket:
                bucket[kd] += 1

    return {
        "summary": {
            "total_cards": len(entries),
            "kept": sum(1 for e in entries if e.get("keep_decision") == "keep"),
            "beam_kept": sum(1 for e in entries if e.get("keep_decision") == "beam_keep"),
            "discarded": sum(1 for e in entries if e.get("keep_decision") == "discard"),
            "pending": sum(1 for e in entries if e.get("keep_decision") in (None, "pending")),
            "ledger_runs": lb["ledger_runs"],
            "wave_count": len(waves),
            "platforms_present": lb["platforms_present"],
        },
        "leaderboard": entries[:100],
        "waves": [waves[k] for k in sorted(waves)],
        "recent_ledger": recent_ledger[-50:],
    }


def _handle_exp_evaluate(args: argparse.Namespace, _epic_mod: Any) -> int:
    res = evaluate_wave(
        args.epic,
        wave=args.wave,
        strategy=args.strategy,
        beam_width=args.beam_width,
        restore_discard=args.restore_discard,
        accept_remote_card=getattr(args, "accept_remote_card", False),
        platform=getattr(args, "platform", None),
    )
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        print(f"exp evaluate {res['epic']} wave={res['wave']} strategy={res['strategy']}: {len(res['results'])} evaluated")
        for r in res["results"]:
            plat_tag = f" platform={r['platform']}" if r.get("platform") else ""
            print(f"  {r['card_id']}:{plat_tag} {r['metric_name']}={r['candidate_value']} (delta={r['delta']}) -> {r['keep_decision']}")
    return 0


def _handle_exp_compare(args: argparse.Namespace, _epic_mod: Any) -> int:
    ep_target = args.epic
    if ep_target is None:
        repo_root = epic_mod._resolve_cli_repo_root(getattr(args, "repo", None))
        epics = _discover_epics(repo_root)
        for ep in epics:
            cards, _ = epic_mod.load_cards(ep)
            if args.exp_a in cards and args.exp_b in cards:
                ep_target = ep.root
                break
        if ep_target is None:
            raise epic_mod.CnsError(f"Could not find an epic containing both {args.exp_a} and {args.exp_b}; pass --epic")
    res = compare_experiments(ep_target, args.exp_a, args.exp_b)
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        a, b = res["exp_a"], res["exp_b"]
        pa = f" [{a['platform']}]" if a.get("platform") else ""
        pb = f" [{b['platform']}]" if b.get("platform") else ""
        print(f"{a['id']}{pa}: {a['candidate_value']} ({a['keep_decision']}) vs {b['id']}{pb}: {b['candidate_value']} ({b['keep_decision']}) | winner={res['winner'] or 'tie'}")
        if res.get("warning"):
            print(f"WARNING: {res['warning']}")
    return 0


def _handle_exp_leaderboard(args: argparse.Namespace, _epic_mod: Any) -> int:
    repo_root = epic_mod._resolve_cli_repo_root(getattr(args, "repo", None))
    res = build_leaderboard(
        repo_root,
        epic_path=args.epic,
        wave=args.wave,
        platform=getattr(args, "platform", None),
    )
    if args.as_json:
        print(json.dumps(res, indent=2))
    else:
        plats = res.get("platforms_present") or []
        plat_hdr = f", platforms={','.join(plats)}" if plats else ""
        filter_hdr = f", filter={res['platform_filter']}" if res.get("platform_filter") else ""
        print(f"Experiments leaderboard ({res['total']} cards, {res['ledger_runs']} ledger runs{plat_hdr}{filter_hdr}):")
        for e in res["entries"]:
            plat_col = e.get("platform") or "-"
            print(
                f"  [{e['keep_decision']}] {e['epic']}/{e['id']} wave={e['wave']} "
                f"platform={plat_col} {e['metric_name']}={e['candidate_value']} (delta={e['delta']})"
            )
    return 0


def register_cli(subparsers: Any, common_parent: Any) -> None:
    """Register ``epic.py exp evaluate | compare | leaderboard``."""
    exp_p = subparsers.add_parser("exp", help="run AutoResearch eval ratchets, compare runs, and view leaderboards")
    exp_sub = exp_p.add_subparsers(dest="exp_cmd", required=True)

    ev = exp_sub.add_parser("evaluate", parents=[common_parent], help="evaluate a wave of EXP-* cards and update keep_decision + ledger.jsonl")
    ev.add_argument("--wave", type=int, required=True, help="wave number to evaluate")
    ev.add_argument("--strategy", choices=("greedy", "beam"), default=None, help="selection strategy (default: card strategy or greedy)")
    ev.add_argument("--beam-width", dest="beam_width", type=int, default=3, help="top-k frontier width in beam mode (default: 3)")
    ev.add_argument("--platform", default=None, help="optional hardware platform tag (e.g. H100, M4-Max, 4090) for ledger and card bucketing")
    ev.add_argument("--restore-discard", dest="restore_discard", action="store_true", help="safely restore declared editable_paths on discard without git reset --hard")
    ev.add_argument("--accept-remote-card", dest="accept_remote_card", action="store_true", help="leader-only consent override for non-dangerous peer cards")
    ev.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    ev.set_defaults(_module_handler=_handle_exp_evaluate)

    cmp_p = exp_sub.add_parser("compare", help="compare two EXP-* experiment cards side by side")
    cmp_p.add_argument("exp_a", help="first EXP-* card ID")
    cmp_p.add_argument("exp_b", help="second EXP-* card ID")
    cmp_p.add_argument("--epic", type=Path, default=None, help="epic folder containing the experiment cards")
    cmp_p.add_argument("--repo", type=Path, default=None, help="repository root")
    cmp_p.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    cmp_p.set_defaults(_module_handler=_handle_exp_compare)

    lb = exp_sub.add_parser("leaderboard", help="show ranked EXP-* experiments across an epic or repository")
    lb.add_argument("--epic", type=Path, default=None, help="optional epic folder filter")
    lb.add_argument("--wave", type=int, default=None, help="optional wave filter")
    lb.add_argument("--platform", default=None, help="optional hardware platform filter (case-insensitive, e.g. H100, M4-Max)")
    lb.add_argument("--repo", type=Path, default=None, help="repository root")
    lb.add_argument("--json", dest="as_json", action="store_true", help="emit JSON output")
    lb.set_defaults(_module_handler=_handle_exp_leaderboard)
