"""Controllable Role-Stack Bake-Off Engine, Dispatch Gate & 1200x630 Scorecard for EOS.

Pure Python 3.9+/3.10+ stdlib + PyYAML + sibling EOS modules (zero third-party
runtime dependencies, zero network imports, zero ``shell=True``).

Provides:
  1. Pure formalizable finite gate ``evaluate_bakeoff_dispatch_gate()`` (32 states
     -> 5 deterministic decisions, ready for Lean 4 export).
  2. Role-stack specification ``RoleStackSpec`` and ``parse_stack_spec()``.
  3. Zero-runner Mode 1 ``compare_bakeoff_runs()`` (``eos bakeoff compare``) for
     any two worktrees/branches sharing ``card_uid`` and ``forked_from_commit``.
  4. Lean sequential single-card Mode 2 ``run_bakeoff()`` (``eos bakeoff run``)
     with pre-flight ``evaluate_zero_trust_claim_gate()``, ``check_peer_card_safety()``,
     ``evaluate_bakeoff_dispatch_gate()``, isolated ``cns_worktree.spawn_worktree()``
     worktrees at the exact same base SHA, and strictly scrubbed per-stack runner env
     via ``build_bakeoff_runner_env()``.
  5. Privacy-scrubbed ``1200x630`` dark-mode SVG and Markdown Scorecards verified
     against ``cns_site.check_public_secret_hygiene()``, plus ``0o600`` symlink-safe
     storage under ``.eos-local/bakeoffs/`` and ``list_bakeoff_reports()``.
"""

from __future__ import annotations

import fnmatch
import hashlib
import json
import math
import os
import re
import shlex
import subprocess
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Mapping, Sequence
from xml.sax.saxutils import escape as _xml_escape

try:
    from _atomic import atomic_write_json
except ImportError:  # pragma: no cover - package-relative fallback
    from ._atomic import atomic_write_json

try:
    import cns_config
    import cns_device
    import cns_privacy
    import cns_replay
    import cns_rewind
    import cns_sandbox
    import cns_security
    import cns_site
    import cns_trust
    import cns_worktree
    from cns_version import CNS_VERSION
except ImportError:  # pragma: no cover - package-relative fallback
    from . import (
        cns_config,
        cns_device,
        cns_privacy,
        cns_replay,
        cns_rewind,
        cns_sandbox,
        cns_security,
        cns_site,
        cns_trust,
        cns_worktree,
    )
    from .cns_version import CNS_VERSION


BAKEOFF_DISPATCH_GATE_DECISIONS: tuple[str, ...] = (
    "allow_bakeoff_run",
    "deny_private_card_external_runner",
    "deny_missing_worktree_isolation",
    "deny_zero_trust_failed",
    "deny_push_or_automerge_forbidden",
)

VALID_BILLING_MODES: tuple[str, ...] = ("api", "subscription", "local")
VALID_EFFORTS: tuple[str, ...] = ("low", "medium", "high")
BAKEOFF_STORAGE_REL: str = ".eos-local/bakeoffs"
DEFAULT_TIMEOUT_SECONDS: float = 300.0
MINIMAL_SAFE_PATH: str = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"

_FORBIDDEN_CREDENTIAL_ENVS: frozenset[str] = frozenset(
    {
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "SSH_AUTH_SOCK",
        "SSH_AGENT_PID",
    }
)
_ENV_VAR_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9._:/+-]+$")
_VERIFY_LINE_RE = re.compile(r"^([A-Za-z0-9 ()_-]+?)\s*:\s*(.*)$")
_UNCHECKED_BOX_RE = re.compile(r"^\s*[-*]\s*\[\s\]\s+", re.MULTILINE)
_URL_RE = re.compile(r"(?i)\b(?:https?|ftp|file)://[^\s<>\"']+")
_SCRIPT_TAG_RE = re.compile(r"(?i)<\s*/?\s*script\b[^>]*>")
_SHA_HEX_RE = re.compile(r"^[0-9a-fA-F]{7,64}$")
_RETRY_HINT_RE = re.compile(r"\b(?:retry|reopen|verify_fail|failed|rewind)\b", re.IGNORECASE)


class BakeoffError(ValueError):
    """Raised when bake-off configuration, lineage, isolation, or grading fails."""


def _utc_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _has_control_chars(value: str) -> bool:
    for ch in value:
        code = ord(ch)
        if code < 32 or (0x7F <= code <= 0x9F):
            return True
    return False


class RubricError(BakeoffError):
    """Raised when a declarative weighted rubric specification or evidence payload is invalid."""


_VALID_RUBRIC_OPS: frozenset[str] = frozenset({"bool", "score", "gte", "lte", "gt", "lt", "eq"})


@dataclass(frozen=True)
class RubricCriterion:
    """One declarative weighted criterion (with optional hard-fail gate) in a :class:`RubricSpec`."""

    id: str
    weight: float
    hard_fail: bool = False
    min_score: float = 1.0
    op: str = "score"
    target: float | bool | None = None
    metric: str = ""
    description: str = ""

    def __post_init__(self) -> None:
        cid = str(self.id or "").strip()
        if not cid or _has_control_chars(cid):
            raise RubricError(f"Invalid rubric criterion id: {self.id!r}")
        if isinstance(self.weight, bool):
            raise RubricError(f"Criterion {cid!r} weight cannot be boolean")
        try:
            w = float(self.weight)
        except (TypeError, ValueError) as exc:
            raise RubricError(f"Criterion {cid!r} has invalid weight {self.weight!r}") from exc
        if not math.isfinite(w) or w <= 0.0:
            raise RubricError(f"Criterion {cid!r} weight must be finite > 0, got {w!r}")
        try:
            ms = float(self.min_score)
        except (TypeError, ValueError) as exc:
            raise RubricError(f"Criterion {cid!r} has invalid min_score {self.min_score!r}") from exc
        if not math.isfinite(ms) or ms < 0.0 or ms > 1.0:
            raise RubricError(f"Criterion {cid!r} min_score must be in [0.0, 1.0], got {ms!r}")
        clean_op = str(self.op or "score").strip().lower()
        if clean_op not in _VALID_RUBRIC_OPS:
            raise RubricError(f"Criterion {cid!r} op {clean_op!r} must be one of {sorted(_VALID_RUBRIC_OPS)}")
        object.__setattr__(self, "id", cid)
        object.__setattr__(self, "weight", w)
        object.__setattr__(self, "hard_fail", bool(self.hard_fail))
        object.__setattr__(self, "min_score", ms)
        object.__setattr__(self, "op", clean_op)
        object.__setattr__(self, "metric", str(self.metric or "").strip() or cid)
        object.__setattr__(self, "description", str(self.description or "").strip())


@dataclass(frozen=True)
class RubricSpec:
    """Pure-stdlib declarative weighted rubric specification with hard-fail gates."""

    name: str
    criteria: tuple[RubricCriterion, ...]
    pass_threshold: float = 0.7
    version: int = 1

    def __post_init__(self) -> None:
        clean_name = str(self.name or "").strip()
        if not clean_name or _has_control_chars(clean_name):
            raise RubricError(f"Invalid rubric name: {self.name!r}")
        if not self.criteria:
            raise RubricError(f"Rubric {clean_name!r} must define at least one criterion")
        seen_ids: set[str] = set()
        for c in self.criteria:
            if c.id in seen_ids:
                raise RubricError(f"Duplicate criterion id {c.id!r} in rubric {clean_name!r}")
            seen_ids.add(c.id)
        if isinstance(self.pass_threshold, bool):
            raise RubricError("Rubric pass_threshold cannot be boolean")
        try:
            pt = float(self.pass_threshold)
        except (TypeError, ValueError) as exc:
            raise RubricError(f"Invalid rubric pass_threshold {self.pass_threshold!r}") from exc
        if not math.isfinite(pt) or pt < 0.0 or pt > 1.0:
            raise RubricError(f"Rubric pass_threshold must be in [0.0, 1.0], got {pt!r}")
        object.__setattr__(self, "name", clean_name)
        object.__setattr__(self, "criteria", tuple(self.criteria))
        object.__setattr__(self, "pass_threshold", pt)
        object.__setattr__(self, "version", int(self.version or 1))

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "RubricSpec":
        if not isinstance(data, Mapping):
            raise RubricError("Rubric spec must be a mapping")
        raw_criteria = data.get("criteria")
        if not isinstance(raw_criteria, Sequence) or isinstance(raw_criteria, (str, bytes)):
            raise RubricError("Rubric spec 'criteria' must be a non-empty list")
        parsed_criteria: list[RubricCriterion] = []
        for idx, item in enumerate(raw_criteria):
            if not isinstance(item, Mapping):
                raise RubricError(f"Rubric criteria[{idx}] must be a mapping")
            parsed_criteria.append(
                RubricCriterion(
                    id=str(item.get("id") or ""),
                    weight=item.get("weight", 1.0),
                    hard_fail=bool(item.get("hard_fail", False)),
                    min_score=item.get("min_score", 1.0),
                    op=str(item.get("op") or "score"),
                    target=item.get("target"),
                    metric=str(item.get("metric") or ""),
                    description=str(item.get("description") or ""),
                )
            )
        return cls(
            name=str(data.get("name") or "rubric"),
            criteria=tuple(parsed_criteria),
            pass_threshold=data.get("pass_threshold", 0.7),
            version=int(data.get("version") or 1),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "name": self.name,
            "pass_threshold": self.pass_threshold,
            "criteria": [
                {
                    "id": c.id,
                    "weight": c.weight,
                    "hard_fail": c.hard_fail,
                    "min_score": c.min_score,
                    "op": c.op,
                    "target": c.target,
                    "metric": c.metric,
                    "description": c.description,
                }
                for c in self.criteria
            ],
        }


DEFAULT_BAKEOFF_RUBRIC = RubricSpec(
    name="cns_bakeoff_default",
    pass_threshold=0.7,
    criteria=(
        RubricCriterion(
            id="protected_clean",
            weight=0.25,
            hard_fail=True,
            min_score=1.0,
            op="bool",
            description="No protected or constitutional paths modified.",
        ),
        RubricCriterion(
            id="verify_passed",
            weight=0.30,
            hard_fail=True,
            min_score=1.0,
            op="bool",
            description="Verification suite passed cleanly.",
        ),
        RubricCriterion(
            id="receipt_parity",
            weight=0.10,
            hard_fail=False,
            min_score=1.0,
            op="bool",
            description="Verify receipt SHA-256 matches card front matter.",
        ),
        RubricCriterion(
            id="skeptic_clean",
            weight=0.15,
            hard_fail=False,
            min_score=0.5,
            op="score",
            description="Zero P0/P1/P2 Skeptic defects.",
        ),
        RubricCriterion(
            id="owns_discipline",
            weight=0.10,
            hard_fail=False,
            min_score=1.0,
            op="bool",
            description="All diff paths stayed within card owns_paths.",
        ),
        RubricCriterion(
            id="first_try",
            weight=0.10,
            hard_fail=False,
            min_score=1.0,
            op="bool",
            description="Passed on first try without retries or rewinds.",
        ),
    ),
)


def load_rubric_spec(source: RubricSpec | Mapping[str, Any] | Path | str) -> RubricSpec:
    """Load a declarative :class:`RubricSpec` from an object, mapping, or symlink-checked JSON/YAML file."""
    if isinstance(source, RubricSpec):
        return source
    if isinstance(source, Mapping):
        return RubricSpec.from_mapping(source)
    if isinstance(source, (Path, str)):
        p = Path(source).expanduser()
        if os.path.islink(str(p)) or p.is_symlink():
            raise RubricError(f"Refusing symlinked rubric file: {p}")
        if not p.is_file():
            raise RubricError(f"Rubric file not found: {p}")
        raw_text = p.read_text(encoding="utf-8")
        if p.suffix.lower() == ".json":
            loaded = json.loads(raw_text)
        else:
            loaded = cns_config.yaml_safe_load(raw_text)
        if not isinstance(loaded, Mapping):
            raise RubricError(f"Rubric file {p.name} must parse as a mapping")
        return RubricSpec.from_mapping(loaded)
    raise RubricError(f"Unsupported rubric source type: {type(source).__name__}")


def _evaluate_criterion_value(crit: RubricCriterion, raw_val: Any) -> tuple[float, bool, str]:
    """Return ``(normalized_score_0_to_1, passed, reason)`` for one criterion."""
    if raw_val is None:
        return 0.0, False, "missing_evidence"
    if crit.op == "bool":
        ok = bool(raw_val)
        sc = 1.0 if ok else 0.0
        return sc, sc >= crit.min_score, ("ok" if ok else "failed_bool_gate")
    if crit.op == "eq":
        ok = raw_val == crit.target
        sc = 1.0 if ok else 0.0
        return sc, sc >= crit.min_score, ("ok" if ok else f"expected {crit.target!r}, got {raw_val!r}")
    if crit.op in ("gte", "lte", "gt", "lt"):
        if isinstance(raw_val, bool):
            return 0.0, False, f"expected numeric for {crit.op}, got bool"
        try:
            num = float(raw_val)
            tgt = float(crit.target) if crit.target is not None else 0.0
        except (TypeError, ValueError):
            return 0.0, False, f"non_numeric_value:{raw_val!r}"
        if not math.isfinite(num) or not math.isfinite(tgt):
            return 0.0, False, "non_finite_numeric_value"
        ops = {
            "gte": num >= tgt,
            "lte": num <= tgt,
            "gt": num > tgt,
            "lt": num < tgt,
        }
        ok = ops[crit.op]
        sc = 1.0 if ok else 0.0
        return sc, sc >= crit.min_score, ("ok" if ok else f"{num} failed {crit.op} {tgt}")
    # Default op == "score"
    if isinstance(raw_val, bool):
        sc = 1.0 if raw_val else 0.0
    else:
        try:
            sc = float(raw_val)
        except (TypeError, ValueError):
            return 0.0, False, f"invalid_score:{raw_val!r}"
        if not math.isfinite(sc):
            return 0.0, False, "non_finite_score"
        sc = max(0.0, min(1.0, sc))
    ok = sc >= crit.min_score
    return sc, ok, ("ok" if ok else f"score {sc:.3f} < min_score {crit.min_score:.3f}")


def grade_rubric(
    rubric: RubricSpec | Mapping[str, Any] | Path | str,
    evidence: Mapping[str, Any],
) -> dict[str, Any]:
    """Evaluate ``evidence`` against ``rubric`` and return a deterministic JSON score breakdown."""
    spec = load_rubric_spec(rubric)
    if not isinstance(evidence, Mapping):
        raise RubricError("Rubric evidence must be a mapping")
    scores_map = evidence.get("scores") if isinstance(evidence.get("scores"), Mapping) else {}
    metrics_map = evidence.get("metrics") if isinstance(evidence.get("metrics"), Mapping) else {}

    total_weight = sum(c.weight for c in spec.criteria)
    weighted_sum = 0.0
    hard_failed: list[str] = []
    breakdown: list[dict[str, Any]] = []

    for crit in spec.criteria:
        if crit.id in evidence:
            raw_val = evidence[crit.id]
        elif crit.metric in evidence:
            raw_val = evidence[crit.metric]
        elif crit.id in scores_map:
            raw_val = scores_map[crit.id]
        elif crit.metric in metrics_map:
            raw_val = metrics_map[crit.metric]
        else:
            raw_val = None

        sc, passed, reason = _evaluate_criterion_value(crit, raw_val)
        norm_w = crit.weight / total_weight
        contrib = round(sc * norm_w, 6)
        weighted_sum += sc * norm_w
        hard_triggered = bool(crit.hard_fail and not passed)
        if hard_triggered:
            hard_failed.append(crit.id)
        breakdown.append(
            {
                "id": crit.id,
                "metric": crit.metric,
                "weight": crit.weight,
                "normalized_weight": round(norm_w, 6),
                "raw_value": raw_val,
                "score": round(sc, 6),
                "weighted_contribution": contrib,
                "min_score": crit.min_score,
                "passed": passed,
                "hard_fail": crit.hard_fail,
                "hard_fail_triggered": hard_triggered,
                "reason": reason,
            }
        )

    weighted_score = round(weighted_sum, 6)
    hard_ok = len(hard_failed) == 0
    passed_all = hard_ok and (weighted_score >= spec.pass_threshold)
    if not hard_ok:
        verdict = "hard_fail"
    elif passed_all:
        verdict = "pass"
    else:
        verdict = "below_threshold"

    return {
        "schema_version": 1,
        "rubric": spec.name,
        "rubric_version": spec.version,
        "verdict": verdict,
        "passed": passed_all,
        "hard_fail_gates_passed": hard_ok,
        "hard_failed_criteria": hard_failed,
        "total_weight": round(total_weight, 6),
        "weighted_score": weighted_score,
        "pass_threshold": spec.pass_threshold,
        "criteria": breakdown,
    }


def _realpath_path(path: Path | str) -> Path:
    return Path(os.path.realpath(os.fspath(Path(path).expanduser())))


def _run_git(
    cwd: Path | str,
    args: list[str],
    *,
    text: bool = True,
    timeout: float = 15.0,
) -> subprocess.CompletedProcess[Any]:
    cmd = ["git", "-C", str(cwd), *args]
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=text,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return subprocess.CompletedProcess(
            cmd,
            returncode=127,
            stdout="" if text else b"",
            stderr=str(exc) if text else str(exc).encode("utf-8", errors="replace"),
        )


def evaluate_bakeoff_dispatch_gate(
    *,
    card_is_private: bool,
    runner_is_external: bool,
    worktree_isolated: bool,
    zero_trust_passed: bool,
    push_or_automerge_requested: bool,
) -> str:
    """Pure finite decision gate for ``eos bakeoff`` dispatch (Lean 4 decidable).

    Fail-closed precedence:
      1. ``push_or_automerge_requested`` -> ``"deny_push_or_automerge_forbidden"``
      2. ``card_is_private and runner_is_external`` -> ``"deny_private_card_external_runner"``
      3. ``not worktree_isolated`` -> ``"deny_missing_worktree_isolation"``
      4. ``not zero_trust_passed`` -> ``"deny_zero_trust_failed"``
      5. Otherwise -> ``"allow_bakeoff_run"``
    """
    if bool(push_or_automerge_requested):
        return "deny_push_or_automerge_forbidden"
    if bool(card_is_private) and bool(runner_is_external):
        return "deny_private_card_external_runner"
    if not bool(worktree_isolated):
        return "deny_missing_worktree_isolation"
    if not bool(zero_trust_passed):
        return "deny_zero_trust_failed"
    return "allow_bakeoff_run"


@dataclass(frozen=True)
class RoleStackSpec:
    """Normalized per-role model stack specification for an EOS bake-off."""

    label: str
    spec_model: str
    coder_model: str
    auditor_model: str
    effort: str = "high"
    billing_mode: str = "api"
    command: tuple[str, ...] = ()
    credential_env: str | None = None
    runner_is_external: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "spec_model": self.spec_model,
            "coder_model": self.coder_model,
            "auditor_model": self.auditor_model,
            "effort": self.effort,
            "billing_mode": self.billing_mode,
            "command": list(self.command),
            "credential_env": self.credential_env,
            "runner_is_external": self.runner_is_external,
        }


def _clean_stack_str(value: Any, field_name: str, *, allow_empty: bool = False) -> str:
    s = str(value if value is not None else "").strip()
    if _has_control_chars(s):
        raise BakeoffError(f"Role stack {field_name} contains control characters")
    if not s and not allow_empty:
        raise BakeoffError(f"Role stack {field_name} must not be empty")
    return s


def _normalize_command_argv(raw_cmd: Any) -> tuple[str, ...]:
    if raw_cmd is None or raw_cmd == "":
        return ()
    if isinstance(raw_cmd, str):
        if _has_control_chars(raw_cmd):
            raise BakeoffError("Role stack command contains control characters")
        parts = tuple(shlex.split(raw_cmd))
    elif isinstance(raw_cmd, Sequence) and not isinstance(raw_cmd, (bytes, bytearray)):
        parts_list: list[str] = []
        for item in raw_cmd:
            part = str(item)
            if "\x00" in part:
                raise BakeoffError("Role stack command arguments must not contain NUL bytes")
            parts_list.append(part)
        parts = tuple(parts_list)
    else:
        raise BakeoffError(f"Role stack command must be a list of strings, got {type(raw_cmd).__name__}")
    for p in parts:
        if "\x00" in p:
            raise BakeoffError("Role stack command arguments must not contain NUL bytes")
    return parts


def _normalize_credential_env(raw_cred: Any) -> str | None:
    if raw_cred is None:
        return None
    clean = str(raw_cred).strip()
    if not clean:
        return None
    if not _ENV_VAR_NAME_RE.fullmatch(clean):
        raise BakeoffError(f"Invalid credential_env variable name: {raw_cred!r}")
    if clean in _FORBIDDEN_CREDENTIAL_ENVS:
        raise BakeoffError(f"Forbidden credential_env {clean!r}: host SCM/SSH tokens cannot be delegated")
    return clean


def _coerce_bool_field(val: Any, *, field_name: str) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low in ("1", "true", "yes", "on"):
            return True
        if low in ("0", "false", "no", "off"):
            return False
    raise BakeoffError(f"Invalid boolean for {field_name}: {val!r}")


def _build_role_stack_from_mapping(data: Mapping[str, Any]) -> RoleStackSpec:
    base_model = _clean_stack_str(
        data.get("model") or data.get("coder_model") or data.get("coder") or data.get("spec_model") or data.get("spec") or "",
        "model",
        allow_empty=True,
    )
    spec_model = _clean_stack_str(data.get("spec_model") or data.get("spec") or base_model, "spec_model")
    coder_model = _clean_stack_str(data.get("coder_model") or data.get("coder") or base_model or spec_model, "coder_model")
    auditor_model = _clean_stack_str(
        data.get("auditor_model") or data.get("auditor") or coder_model,
        "auditor_model",
    )

    raw_effort = _clean_stack_str(data.get("effort") or "high", "effort").lower()
    if not _SAFE_TOKEN_RE.fullmatch(raw_effort):
        raise BakeoffError(f"Invalid effort level: {raw_effort!r}")

    raw_billing = _clean_stack_str(
        data.get("billing_mode") or data.get("billing") or "api",
        "billing_mode",
    ).lower()
    if raw_billing not in VALID_BILLING_MODES:
        raise BakeoffError(
            f"Invalid billing_mode {raw_billing!r}; expected one of {', '.join(VALID_BILLING_MODES)}"
        )

    raw_label = _clean_stack_str(data.get("label") or data.get("name") or "", "label", allow_empty=True)
    if not raw_label:
        if spec_model == coder_model == auditor_model:
            raw_label = f"{coder_model}:{raw_effort}"
        else:
            raw_label = f"{spec_model}/{coder_model}/{auditor_model}:{raw_effort}"

    command = _normalize_command_argv(data.get("command") if "command" in data else data.get("cmd"))
    cred_env = _normalize_credential_env(
        data.get("credential_env")
        if "credential_env" in data
        else (data.get("cred") if "cred" in data else data.get("env"))
    )

    if "runner_is_external" in data and data["runner_is_external"] is not None:
        runner_external = _coerce_bool_field(data["runner_is_external"], field_name="runner_is_external")
    elif "external" in data and data["external"] is not None:
        runner_external = _coerce_bool_field(data["external"], field_name="external")
    else:
        runner_external = raw_billing != "local"

    return RoleStackSpec(
        label=raw_label,
        spec_model=spec_model,
        coder_model=coder_model,
        auditor_model=auditor_model,
        effort=raw_effort,
        billing_mode=raw_billing,
        command=command,
        credential_env=cred_env,
        runner_is_external=runner_external,
    )


def parse_stack_spec(spec: str | Mapping[str, Any] | RoleStackSpec) -> RoleStackSpec:
    """Parse a role-stack string, mapping, or ``RoleStackSpec`` into normalized ``RoleStackSpec``.

    Supported string forms:
      - JSON object string: ``'{"coder_model": "claude-sonnet", "effort": "high"}'``
      - Key-value CSV: ``"spec=gemini-4,coder=claude-sonnet,auditor=gpt-5,effort=high,billing=api"``
      - Compact colon spec: ``"claude-sonnet:high"`` or ``"claude-sonnet:high:subscription"`` or ``"claude-sonnet"``
    """
    if isinstance(spec, RoleStackSpec):
        return _build_role_stack_from_mapping(spec.to_dict())
    if isinstance(spec, Mapping):
        return _build_role_stack_from_mapping(spec)
    if not isinstance(spec, str):
        raise BakeoffError(f"Role stack spec must be str, mapping, or RoleStackSpec, got {type(spec).__name__}")

    raw = spec.strip()
    if not raw or _has_control_chars(raw):
        raise BakeoffError("Role stack spec must be a non-empty string without control characters")

    if raw.startswith("{"):
        try:
            loaded = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise BakeoffError(f"Invalid JSON role stack spec: {exc}") from exc
        if not isinstance(loaded, dict):
            raise BakeoffError("JSON role stack spec must be an object")
        return _build_role_stack_from_mapping(loaded)

    if "=" in raw:
        kv_map: dict[str, Any] = {}
        for chunk in raw.split(","):
            piece = chunk.strip()
            if not piece:
                continue
            if "=" not in piece:
                raise BakeoffError(f"Invalid key=value segment in stack spec: {piece!r}")
            k, v = piece.split("=", 1)
            key_clean = k.strip().lower()
            val_clean = v.strip()
            if not key_clean:
                raise BakeoffError(f"Empty key in stack spec segment: {piece!r}")
            kv_map[key_clean] = val_clean
        return _build_role_stack_from_mapping(kv_map)

    parts = [p.strip() for p in raw.split(":")]
    if len(parts) == 1:
        model_tok = parts[0]
        return _build_role_stack_from_mapping(
            {
                "label": model_tok,
                "spec_model": model_tok,
                "coder_model": model_tok,
                "auditor_model": model_tok,
                "effort": "high",
                "billing_mode": "api",
            }
        )
    if len(parts) == 2:
        model_tok, effort_tok = parts
        return _build_role_stack_from_mapping(
            {
                "label": raw,
                "spec_model": model_tok,
                "coder_model": model_tok,
                "auditor_model": model_tok,
                "effort": effort_tok,
                "billing_mode": "api",
            }
        )
    if len(parts) == 3:
        model_tok, effort_tok, billing_tok = parts
        return _build_role_stack_from_mapping(
            {
                "label": raw,
                "spec_model": model_tok,
                "coder_model": model_tok,
                "auditor_model": model_tok,
                "effort": effort_tok,
                "billing_mode": billing_tok,
            }
        )
    raise BakeoffError(f"Unrecognized compact role stack spec: {spec!r}")


def _resolve_safe_local_dir(primary: Path) -> Path:
    for cand_name in (".cns-local", ".eos-local"):
        cand = primary / cand_name
        if cand.is_symlink():
            raise BakeoffError(f"Refusing symlinked {cand_name} directory: {cand}")
    return cns_config.resolve_repo_state_dir(primary, ".cns-local", ".eos-local")


def _validate_safe_dir_under_eos_local(primary: Path, target_dir: Path, *, label: str) -> Path:
    cns_local = _resolve_safe_local_dir(primary)
    if cns_local.exists() and not _realpath_path(cns_local).is_relative_to(primary):
        raise BakeoffError(f"{cns_local.name} escapes primary repo root: {cns_local}")
    cur = cns_local
    rel = target_dir.relative_to(cns_local)
    for part in rel.parts:
        cur = cur / part
        if cur.is_symlink():
            raise BakeoffError(f"Refusing symlinked {label} directory: {cur}")
    target_dir.mkdir(parents=True, exist_ok=True)
    res = _realpath_path(target_dir)
    if not res.is_relative_to(primary):
        raise BakeoffError(f"{label} resolves outside primary repo root: {res}")
    return res


def build_bakeoff_runner_env(
    repo_root: Path | str,
    worktree_path: Path | str,
    stack: RoleStackSpec | Mapping[str, Any] | str,
    *,
    stack_home: Path | str | None = None,
    stack_tmpdir: Path | str | None = None,
    source_env: Mapping[str, str] | None = None,
    profile: dict[str, Any] | None = None,
    sync_allowlist: bool = True,
) -> dict[str, str]:
    """Build a strictly scrubbed subprocess environment for a single bake-off stack.

    Enforces allowlist-only construction:
      - Minimal ``PATH`` (zero user home ``~/.local/bin`` leakage).
      - Isolated per-stack ``HOME`` and ``TMPDIR`` / ``TMP`` / ``TEMP``.
      - Resource limits via ``cns_sandbox.build_resource_throttle_env()``.
      - Optional non-secret allowlist copy via ``cns_worktree.sync_worktree_env_allowlist()``.
      - Strictly the single ``credential_env`` declared for ``stack`` (never
        ``GH_TOKEN``, ``GITHUB_TOKEN``, ``SSH_AUTH_SOCK``, or other stacks' keys).
    """
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    wt_resolved = cns_worktree.validate_worktree_path(primary, worktree_path)
    if not wt_resolved.is_dir():
        raise BakeoffError(f"Worktree directory does not exist: {wt_resolved}")

    spec = parse_stack_spec(stack)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", spec.label).strip("-") or "stack"
    runner_base = _resolve_safe_local_dir(primary) / "bakeoffs" / "_runner_env" / slug

    if stack_home is not None:
        home_cand = Path(stack_home).expanduser()
        if not home_cand.is_absolute():
            home_cand = primary / home_cand
        if home_cand.is_symlink():
            raise BakeoffError(f"Refusing symlinked stack_home: {home_cand}")
        home_cand.mkdir(parents=True, exist_ok=True)
        resolved_home = _realpath_path(home_cand)
    else:
        resolved_home = _validate_safe_dir_under_eos_local(primary, runner_base / "home", label="stack_home")

    if stack_tmpdir is not None:
        tmp_cand = Path(stack_tmpdir).expanduser()
        if not tmp_cand.is_absolute():
            tmp_cand = primary / tmp_cand
        if tmp_cand.is_symlink():
            raise BakeoffError(f"Refusing symlinked stack_tmpdir: {tmp_cand}")
        tmp_cand.mkdir(parents=True, exist_ok=True)
        resolved_tmp = _realpath_path(tmp_cand)
    else:
        resolved_tmp = _validate_safe_dir_under_eos_local(primary, runner_base / "tmp", label="stack_tmpdir")

    if sync_allowlist:
        cns_worktree.sync_worktree_env_allowlist(primary, wt_resolved)

    eff_profile = (
        dict(profile)
        if isinstance(profile, dict)
        else cns_device.load_effective_device_profile(primary, allow_detect=False)
    )

    env: dict[str, str] = {
        "PATH": MINIMAL_SAFE_PATH,
        "HOME": str(resolved_home),
        "TMPDIR": str(resolved_tmp),
        "TMP": str(resolved_tmp),
        "TEMP": str(resolved_tmp),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUNBUFFERED": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "NO_COLOR": "1",
        "CNS_WORKTREE": str(wt_resolved),
        "CNS_BAKEOFF_STACK_LABEL": spec.label,
        "CNS_BAKEOFF_SPEC_MODEL": spec.spec_model,
        "CNS_BAKEOFF_CODER_MODEL": spec.coder_model,
        "CNS_BAKEOFF_AUDITOR_MODEL": spec.auditor_model,
        "CNS_BAKEOFF_EFFORT": spec.effort,
        "CNS_BAKEOFF_BILLING_MODE": spec.billing_mode,
    }
    env.update(cns_sandbox.build_resource_throttle_env(eff_profile))

    src_env = os.environ if source_env is None else source_env
    if spec.credential_env and spec.credential_env not in _FORBIDDEN_CREDENTIAL_ENVS:
        if spec.credential_env in src_env:
            env[spec.credential_env] = str(src_env[spec.credential_env])

    for forbidden_key in _FORBIDDEN_CREDENTIAL_ENVS:
        env.pop(forbidden_key, None)

    return env


def _parse_frontmatter_text(raw_text: str) -> tuple[dict[str, Any], str]:
    lines = raw_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, raw_text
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
    return {}, raw_text


def _discover_epic_dirs(primary: Path) -> list[Path]:
    found: list[Path] = []
    seen: set[Path] = set()
    skip_dirs = {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "node_modules",
        "__pycache__",
        ".pytest_cache",
        ".lake",
        ".cns-site",
        ".cns-board",
        ".cns-chat",
        ".cns-local",
        ".eos-site",
        ".eos-board",
        ".eos-chat",
        ".eos-local",
        "backups",
    }
    search_roots = [(primary, False)]
    for local_name in (".cns-local", ".eos-local"):
        if (primary / local_name).is_dir():
            search_roots.append((primary / local_name, True))
    for search_root, allow_local in search_roots:
        if not search_root.is_dir() or search_root.is_symlink():
            continue
        for dirpath, dirnames, _filenames in os.walk(search_root, followlinks=False):
            cur = Path(dirpath)
            if cur != primary and (cur / ".git").exists():
                dirnames[:] = []
                continue
            if any((cur / m / "EPIC.md").is_file() and (cur / m / "work").is_dir() for m in ("_cns", "_eos")):
                res = _realpath_path(cur)
                if res.is_relative_to(primary) and res not in seen:
                    seen.add(res)
                    found.append(res)
                dirnames[:] = [d for d in sorted(dirnames) if d not in skip_dirs and d not in ("_cns", "_eos")]
                continue
            kept: list[str] = []
            for d in sorted(dirnames):
                if not allow_local and d in skip_dirs:
                    continue
                if allow_local and d in (".git", "__pycache__", "bakeoffs", "attempts"):
                    continue
                child = cur / d
                if child.is_symlink():
                    continue
                kept.append(d)
            dirnames[:] = kept
    return sorted(found, key=lambda p: p.as_posix())


def _resolve_card_target(
    primary: Path,
    card_id: str,
    *,
    epic: str | Path | None = None,
) -> dict[str, Any]:
    raw_cid = str(card_id or "").strip()
    if not raw_cid or _has_control_chars(raw_cid):
        raise BakeoffError(f"Invalid card_id: {card_id!r}")

    epic_hint = epic
    pure_cid = raw_cid
    if "/" in raw_cid:
        parts = [p.strip() for p in raw_cid.split("/") if p.strip()]
        if len(parts) != 2:
            raise BakeoffError(f"Invalid card reference: {card_id!r}")
        if epic_hint is None:
            epic_hint = parts[0]
        pure_cid = parts[1]

    if not _SAFE_ID_RE.fullmatch(pure_cid):
        raise BakeoffError(f"Invalid card_id token: {pure_cid!r}")

    candidate_epics = _discover_epic_dirs(primary)
    if epic_hint is not None:
        hint_str = str(epic_hint).strip()
        hint_path = Path(hint_str)
        matched_epics: list[Path] = []
        for ep in candidate_epics:
            ep_rel = ep.relative_to(primary).as_posix()
            if ep.name == hint_str or ep_rel == hint_str.strip("/"):
                matched_epics.append(ep)
            elif hint_path.is_absolute() and _realpath_path(hint_path) == ep:
                matched_epics.append(ep)
            elif (primary / hint_str).exists() and _realpath_path(primary / hint_str) == ep:
                matched_epics.append(ep)
        if not matched_epics and any((primary / hint_str / m / "work").is_dir() for m in ("_cns", "_eos")):
            cand_ep = _realpath_path(primary / hint_str)
            if cand_ep.is_relative_to(primary):
                matched_epics = [cand_ep]
        candidate_epics = matched_epics

    hits: list[tuple[Path, Path]] = []
    for ep in candidate_epics:
        card_file = cns_config.resolve_epic_meta_dir(ep) / "work" / f"{pure_cid}.md"
        if card_file.is_symlink():
            raise BakeoffError(f"Refusing symlinked card file: {card_file}")
        if card_file.is_file():
            res_card = _realpath_path(card_file)
            if not res_card.is_relative_to(primary):
                raise BakeoffError(f"Card file escapes repo root: {card_file}")
            hits.append((ep, res_card))

    if not hits:
        raise BakeoffError(f"Card {card_id!r} not found in repository {primary}")
    if len(hits) > 1:
        names = ", ".join(ep.name for ep, _ in hits)
        raise BakeoffError(f"Card {pure_cid!r} is ambiguous across epics ({names}); pass epic=")

    ep_dir, card_path = hits[0]
    raw_text = card_path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter_text(raw_text)
    epic_id = ep_dir.name
    epic_rel = ep_dir.relative_to(primary).as_posix()
    card_uid = f"{epic_id}/{pure_cid}"

    card_is_private = bool(
        cns_privacy.card_matches_private_policy(card_meta=meta, repo_root=primary)
        or cns_privacy.is_epic_in_private_stream(primary, ep_dir)
    )

    return {
        "epic_id": epic_id,
        "epic_dir": ep_dir,
        "epic_rel": epic_rel,
        "card_id": pure_cid,
        "card_uid": card_uid,
        "card_path": card_path,
        "meta": meta,
        "body": body,
        "card_is_private": card_is_private,
    }


def _try_resolve_card_optional(
    primary: Path,
    card_uid: str | None,
    *,
    epic: str | Path | None = None,
) -> dict[str, Any] | None:
    if not card_uid:
        return None
    try:
        return _resolve_card_target(primary, card_uid, epic=epic)
    except BakeoffError:
        return None


def _run_preflight_security(
    primary: Path,
    card_info: dict[str, Any],
    *,
    any_external_runner: bool,
    push_or_automerge_requested: bool,
    actor_class: str = "solo",
    is_sandboxed: bool = True,
    accept_remote_flag: bool = False,
) -> dict[str, Any]:
    meta = card_info["meta"]
    body = card_info["body"]
    card_uid = card_info["card_uid"]
    card_id = card_info["card_id"]
    epic_id = card_info["epic_id"]

    cfg = cns_config.load_repo_config(repo_root=primary)
    protected_paths = cns_config.get_protected_paths(cfg)
    prot_hits, risk_hits = cns_trust.check_peer_card_safety(meta, body, protected_paths=protected_paths)
    card_risk = "dangerous" if (prot_hits or risk_hits) else "normal"

    canonical_sha = cns_security.canonical_card_execution_hash(meta, body)
    ident = cns_config.resolve_local_identity(primary, cfg)
    local_handle = str(ident.get("handle") or "").strip().lower()
    author_handle = str(meta.get("created_by") or "").strip().lower()
    team_cfg = cfg.get("team") if isinstance(cfg.get("team"), dict) else {}
    multi_user = str(team_cfg.get("mode") or "solo").strip().lower() == "multi_user"

    full_approved = cns_security.is_card_approved(
        primary,
        card_uid,
        canonical_sha,
        require_protected_approval=bool(prot_hits),
        require_high_risk_approval=bool(risk_hits),
    )
    basic_approved = cns_security.is_card_approved(primary, card_uid, canonical_sha)

    if not multi_user and (not author_handle or author_handle == local_handle or author_handle == "owner"):
        card_trust = "peer_full_approved" if full_approved else "local_author"
    elif full_approved:
        card_trust = "peer_full_approved"
    elif basic_approved:
        card_trust = "peer_basic_approved"
    else:
        card_trust = "peer_unapproved"

    # Dangerous cards fail closed unless explicitly human-approved for protected/high-risk ops.
    if card_risk == "dangerous" and not full_approved:
        raise cns_trust.DangerousCardError(
            card_uid,
            protected_hits=prot_hits,
            risk_hits=risk_hits,
            epic_hint=epic_id,
            card_id=card_id,
        )

    eff_actor = actor_class
    if eff_actor not in cns_trust.VALID_ACTOR_CLASSES:
        raise BakeoffError(f"Invalid actor_class: {actor_class!r}")

    zt_decision = cns_trust.evaluate_zero_trust_claim_gate(
        eff_actor,
        bool(is_sandboxed),
        card_trust,
        card_risk,
        bool(accept_remote_flag),
        "within_quota",
    )
    if zt_decision == "deny_dangerous_card":
        raise cns_trust.DangerousCardError(
            card_uid,
            protected_hits=prot_hits,
            risk_hits=risk_hits,
            epic_hint=epic_id,
            card_id=card_id,
        )

    zero_trust_passed = zt_decision == "allow"
    dispatch_decision = evaluate_bakeoff_dispatch_gate(
        card_is_private=bool(card_info["card_is_private"]),
        runner_is_external=bool(any_external_runner),
        worktree_isolated=True,
        zero_trust_passed=zero_trust_passed,
        push_or_automerge_requested=bool(push_or_automerge_requested),
    )

    if dispatch_decision == "deny_push_or_automerge_forbidden":
        raise ValueError("git push and auto-merge are forbidden during eos bakeoff")
    if dispatch_decision == "deny_private_card_external_runner":
        raise cns_privacy.PrivacyPolicyError(
            f"Refusing to dispatch private card {card_uid!r} to an external runner",
            decision="block_private_in_tracked_path",
            details={"card_uid": card_uid},
        )
    if dispatch_decision == "deny_missing_worktree_isolation":
        raise BakeoffError("Worktree isolation is mandatory for eos bakeoff run")
    if dispatch_decision == "deny_zero_trust_failed":
        raise BakeoffError(f"Zero-trust pre-flight gate denied bake-off ({zt_decision})")

    return {
        "zero_trust_decision": zt_decision,
        "dispatch_decision": dispatch_decision,
        "canonical_sha": canonical_sha,
        "protected_paths": protected_paths,
    }


def _resolve_git_commit(primary: Path, ref: str) -> str:
    clean = str(ref or "").strip()
    if not clean or _has_control_chars(clean) or clean.startswith("-"):
        raise BakeoffError(f"Invalid Git ref/commit: {ref!r}")
    proc = _run_git(primary, ["rev-parse", "--verify", "--quiet", f"{clean}^{{commit}}"])
    if proc.returncode != 0 or not proc.stdout.strip():
        raise BakeoffError(f"Cannot resolve Git commit {ref!r} in {primary}")
    return proc.stdout.strip()


def _resolve_run_target(
    primary: Path,
    run_spec: str | Path | Mapping[str, Any],
    *,
    default_label: str,
    explicit_stack: RoleStackSpec | Mapping[str, Any] | str | None = None,
) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    if isinstance(run_spec, Mapping):
        overrides = dict(run_spec)
        raw_target = overrides.get("worktree") or overrides.get("path") or overrides.get("branch") or overrides.get("head_sha")
        if not raw_target:
            raise BakeoffError(f"Attempt spec for {default_label} must provide worktree, path, branch, or head_sha")
    else:
        raw_target = run_spec

    target_str = str(raw_target or "").strip()
    if not target_str or _has_control_chars(target_str):
        raise BakeoffError(f"Invalid bake-off target for {default_label}: {raw_target!r}")

    wt_path: Path | None = None
    branch: str | None = str(overrides.get("branch") or "").strip() or None
    head_sha: str | None = str(overrides.get("head_sha") or "").strip() or None
    lineage: dict[str, Any] | None = None

    discovered = cns_worktree.discover_worktrees(primary)
    # Check whether target_str refers to an existing directory/worktree path.
    cand_path = Path(target_str).expanduser()
    if not cand_path.is_absolute():
        rel_cand = primary / cand_path
    else:
        rel_cand = cand_path

    if rel_cand.exists():
        wt_path = cns_worktree.validate_worktree_path(primary, rel_cand)
        matched = next((w for w in discovered if Path(w["path"]) == wt_path), None)
        if matched is None:
            raise BakeoffError(f"Path {wt_path} is not a registered Git worktree for {primary}")
        branch = branch or matched.get("branch")
        head_sha = head_sha or matched.get("head_sha")
        lineage = matched.get("forked_from")
    else:
        # Check if target_str matches a discovered worktree branch.
        matched = next((w for w in discovered if w.get("branch") == target_str), None)
        if matched is not None and matched.get("exists"):
            wt_path = Path(matched["path"])
            branch = branch or matched.get("branch")
            head_sha = head_sha or matched.get("head_sha")
            lineage = matched.get("forked_from")
        else:
            head_sha = _resolve_git_commit(primary, target_str)
            if branch is None and not _SHA_HEX_RE.fullmatch(target_str):
                branch = target_str

    if not head_sha and wt_path is not None:
        head_sha = _resolve_git_commit(wt_path, "HEAD")
    if not head_sha:
        raise BakeoffError(f"Could not resolve HEAD commit for {default_label}")

    if explicit_stack is not None:
        stack_spec = parse_stack_spec(explicit_stack)
    elif overrides.get("stack") is not None:
        stack_spec = parse_stack_spec(overrides["stack"])
    else:
        stack_spec = parse_stack_spec(
            {
                "label": overrides.get("label") or branch or (wt_path.name if wt_path else default_label),
                "spec_model": overrides.get("spec_model") or "unknown",
                "coder_model": overrides.get("coder_model") or "unknown",
                "auditor_model": overrides.get("auditor_model") or "unknown",
                "effort": overrides.get("effort") or "high",
                "billing_mode": overrides.get("billing_mode") or "api",
                "runner_is_external": overrides.get("runner_is_external"),
            }
        )

    forked_from_commit = overrides.get("forked_from_commit") or overrides.get("base_commit")
    if not forked_from_commit and isinstance(lineage, dict):
        forked_from_commit = lineage.get("base_commit")
    if forked_from_commit:
        forked_from_commit = _resolve_git_commit(primary, str(forked_from_commit))

    card_uid_found = overrides.get("card_uid")
    if not card_uid_found and isinstance(lineage, dict):
        card_uid_found = lineage.get("card_uid")

    return {
        "wt_path": wt_path,
        "branch": branch,
        "head_sha": head_sha,
        "forked_from_commit": forked_from_commit,
        "card_uid": str(card_uid_found).strip() if card_uid_found else None,
        "stack": stack_spec,
        "overrides": overrides,
    }


def _resolve_shared_base_commit(
    primary: Path,
    run_a: dict[str, Any],
    run_b: dict[str, Any],
    *,
    explicit_base_commit: str | None = None,
) -> str:
    rev_a = run_a["head_sha"]
    rev_b = run_b["head_sha"]

    if explicit_base_commit is not None:
        base_sha = _resolve_git_commit(primary, explicit_base_commit)
    else:
        ff_a = run_a.get("forked_from_commit")
        ff_b = run_b.get("forked_from_commit")
        if ff_a and ff_b:
            if ff_a != ff_b:
                raise BakeoffError(
                    f"Runs do not share the same forked_from_commit base SHA ({ff_a[:12]} != {ff_b[:12]})"
                )
            base_sha = ff_a
        elif ff_a or ff_b:
            base_sha = ff_a or ff_b
        else:
            mb_proc = _run_git(primary, ["merge-base", rev_a, rev_b])
            if mb_proc.returncode != 0 or not mb_proc.stdout.strip():
                raise BakeoffError("Runs do not share a common Git merge-base commit")
            base_sha = mb_proc.stdout.strip()

    for label, rev in (("run_a", rev_a), ("run_b", rev_b)):
        anc = _run_git(primary, ["merge-base", "--is-ancestor", base_sha, rev])
        if anc.returncode != 0:
            raise BakeoffError(f"Base commit {base_sha[:12]} is not an ancestor of {label} ({rev[:12]})")
    return base_sha


def _matches_any_glob(rel_path: str, patterns: Sequence[str]) -> bool:
    norm = cns_security._normalize_rel_path(rel_path)
    if not norm:
        return False
    for pat in patterns:
        p_norm = cns_security._normalize_rel_path(str(pat))
        if not p_norm:
            continue
        if p_norm.endswith("/**"):
            prefix = p_norm[:-3]
            if prefix and (norm == prefix or norm.startswith(prefix + "/")):
                return True
        if fnmatch.fnmatchcase(norm, p_norm):
            return True
        try:
            if PurePosixPath(norm).match(p_norm):
                return True
        except ValueError:
            pass
    return False


def _is_protected_file(rel_path: str, protected_paths: Sequence[str]) -> bool:
    norm = cns_security._normalize_rel_path(rel_path)
    for pat in protected_paths:
        if cns_security._matches_protected_pattern(norm, str(pat), case_insensitive=True):
            return True
    return False


def _collect_attempt_diff_stats(
    primary: Path,
    *,
    wt_path: Path | None,
    head_sha: str,
    base_commit: str,
) -> dict[str, Any]:
    changed_files: list[str] = []
    seen_files: set[str] = set()
    lines_added = 0
    lines_deleted = 0

    if wt_path is not None and wt_path.is_dir():
        ns_proc = _run_git(
            wt_path,
            ["-c", "core.quotepath=false", "diff", "--no-renames", "--numstat", "-z", base_commit],
            text=False,
        )
    else:
        ns_proc = _run_git(
            primary,
            ["-c", "core.quotepath=false", "diff", "--no-renames", "--numstat", "-z", f"{base_commit}..{head_sha}"],
            text=False,
        )

    if ns_proc.returncode == 0 and ns_proc.stdout:
        tokens = ns_proc.stdout.decode("utf-8", errors="replace").split("\x00")
        idx = 0
        while idx < len(tokens):
            tok = tokens[idx]
            idx += 1
            if not tok:
                continue
            parts = tok.split("\t", 2)
            if len(parts) != 3:
                continue
            add_s, del_s, path_s = parts
            paths_to_add: list[str] = []
            if path_s == "":
                if idx + 1 < len(tokens):
                    paths_to_add.extend([tokens[idx], tokens[idx + 1]])
                    idx += 2
                else:
                    continue
            else:
                paths_to_add.append(path_s)
            for raw_p in paths_to_add:
                norm = cns_security._normalize_rel_path(raw_p)
                if norm and norm not in seen_files:
                    seen_files.add(norm)
                    changed_files.append(norm)
            if add_s.isdigit():
                lines_added += int(add_s)
            if del_s.isdigit():
                lines_deleted += int(del_s)

    if wt_path is not None and wt_path.is_dir():
        untracked_proc = _run_git(
            wt_path,
            ["-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard", "-z"],
            text=False,
        )
        if untracked_proc.returncode == 0 and untracked_proc.stdout:
            for raw_tok in untracked_proc.stdout.split(b"\x00"):
                if not raw_tok:
                    continue
                rel = cns_security._normalize_rel_path(raw_tok.decode("utf-8", errors="replace"))
                if not rel:
                    continue
                if cns_worktree._is_untracked_eos_bytecode("??", rel):
                    continue
                if rel not in seen_files:
                    seen_files.add(rel)
                    changed_files.append(rel)
                    cand = wt_path / rel
                    if cand.is_file() and not cand.is_symlink():
                        try:
                            data = cand.read_bytes()
                            if b"\x00" not in data[:4096]:
                                lines_added += len(data.decode("utf-8", errors="replace").splitlines())
                        except OSError:
                            pass

    return {
        "files_changed": len(changed_files),
        "changed_paths": sorted(changed_files),
        "lines_added": lines_added,
        "lines_deleted": lines_deleted,
        "churn": lines_added + lines_deleted,
    }


def _read_artifact_text(
    primary: Path,
    *,
    wt_path: Path | None,
    head_sha: str,
    rel_path: str,
) -> tuple[str | None, bytes | None]:
    if wt_path is not None and wt_path.is_dir():
        cand = wt_path / rel_path
        if cand.is_file() and not cand.is_symlink():
            resolved = _realpath_path(cand)
            if resolved.is_relative_to(_realpath_path(wt_path)):
                raw_bytes = resolved.read_bytes()
                return raw_bytes.decode("utf-8", errors="replace"), raw_bytes
        return None, None
    proc = _run_git(primary, ["show", f"{head_sha}:{rel_path}"], text=False)
    if proc.returncode == 0 and proc.stdout is not None:
        return proc.stdout.decode("utf-8", errors="replace"), proc.stdout
    return None, None


def _parse_verify_receipt(
    raw_text: str | None,
    raw_bytes: bytes | None,
    *,
    card_meta: dict[str, Any],
    verify_rel_path: str,
) -> dict[str, Any]:
    if raw_text is None or raw_bytes is None:
        return {
            "present": False,
            "status": "MISSING",
            "verify_passed": False,
            "exit_code": None,
            "duration_s": None,
            "receipt_sha256": "",
            "receipt_parity": False,
        }

    fields: dict[str, str] = {}
    for line in raw_text.splitlines()[:40]:
        if line.startswith("--- STDOUT"):
            break
        m = _VERIFY_LINE_RE.match(line)
        if m:
            fields[m.group(1).strip().lower()] = m.group(2).strip()

    status = str(fields.get("status") or "").strip().upper()
    if "INVALIDATED_BY_REWIND" in status:
        status = "INVALIDATED_BY_REWIND"
    elif status not in ("PASS", "FAIL", "TIMEOUT"):
        status = "PASS" if fields.get("exit code") == "0" else ("FAIL" if fields.get("exit code") else "PASS")

    try:
        exit_code = int(fields["exit code"]) if "exit code" in fields else (0 if status == "PASS" else 1)
    except ValueError:
        exit_code = 0 if status == "PASS" else 1

    dur_val: float | None = None
    if "duration (s)" in fields:
        try:
            dur_val = round(max(0.0, float(fields["duration (s)"])), 3)
        except ValueError:
            dur_val = None

    digest = hashlib.sha256(raw_bytes).hexdigest()
    receipt_sha256 = f"sha256:{digest}"

    recorded_hashes = card_meta.get("evidence_hashes")
    parity = True
    if isinstance(recorded_hashes, dict) and recorded_hashes:
        verify_name = Path(verify_rel_path).name
        matched_rec = (
            recorded_hashes.get(verify_rel_path)
            or recorded_hashes.get(f"evidence/{verify_name}")
            or recorded_hashes.get(verify_name)
        )
        if matched_rec is None:
            for k, v in recorded_hashes.items():
                if str(k).replace("\\", "/").endswith(f"/{verify_name}") or str(k) == verify_name:
                    matched_rec = v
                    break
        if matched_rec is not None:
            norm_rec = str(matched_rec).strip().lower()
            if norm_rec.startswith("sha256:"):
                norm_rec = norm_rec[len("sha256:") :]
            parity = norm_rec == digest.lower()
        else:
            parity = False

    passed = (status == "PASS") and (exit_code == 0)
    return {
        "present": True,
        "status": status,
        "verify_passed": passed,
        "exit_code": exit_code,
        "duration_s": dur_val,
        "receipt_sha256": receipt_sha256,
        "receipt_parity": bool(passed and parity),
    }


def _count_history_retries(card_body: str) -> int:
    if not card_body:
        return 0
    count = 0
    in_history = False
    for line in card_body.splitlines():
        if re.match(r"^##\s+History\s*$", line, re.IGNORECASE):
            in_history = True
            continue
        if in_history and re.match(r"^##(?!#)\s+", line):
            break
        if in_history and _RETRY_HINT_RE.search(line):
            count += 1
    return count


def _lookup_usage_cost(
    primary: Path,
    *,
    card_uid: str | None,
    stack: RoleStackSpec,
) -> tuple[float | None, int]:
    if not card_uid:
        return None, 0
    try:
        ledger = cns_device.load_usage_ledger(primary)
    except Exception:  # noqa: BLE001
        return None, 0
    events = ledger.get("events") if isinstance(ledger, dict) else None
    if not isinstance(events, list):
        return None, 0

    total_cost = 0.0
    matched_any = False
    rewind_events = 0
    models = {stack.spec_model.lower(), stack.coder_model.lower(), stack.auditor_model.lower()}
    for ev in events:
        if not isinstance(ev, dict):
            continue
        if str(ev.get("card_uid") or "").strip() != card_uid:
            continue
        ev_model = str(ev.get("model") or "").strip().lower()
        ev_actor = str(ev.get("actor") or "").strip().lower()
        if ev_model and ev_model not in models and ev_actor != stack.label.lower():
            continue
        if str(ev.get("kind") or "") == "rework_rewind" or str(ev.get("attempt_outcome") or "") == "rework_rewind":
            rewind_events += 1
        try:
            c = float(ev.get("cost_usd") or 0.0)
        except (TypeError, ValueError):
            c = 0.0
        total_cost += max(0.0, c)
        matched_any = True
    return (round(total_cost, 6) if matched_any else None), rewind_events


def _grade_bakeoff_attempt(
    primary: Path,
    *,
    resolved_run: dict[str, Any],
    base_commit: str,
    card_info: dict[str, Any] | None,
    protected_paths: tuple[str, ...],
    runner_duration_s: float | None = None,
    runner_exit_code: int | None = None,
    runner_timed_out: bool = False,
) -> dict[str, Any]:
    wt_path: Path | None = resolved_run.get("wt_path")
    branch: str | None = resolved_run.get("branch")
    head_sha: str = resolved_run["head_sha"]
    stack: RoleStackSpec = resolved_run["stack"]
    overrides: dict[str, Any] = resolved_run.get("overrides") or {}

    diff_stats = _collect_attempt_diff_stats(
        primary,
        wt_path=wt_path,
        head_sha=head_sha,
        base_commit=base_commit,
    )
    changed_paths = diff_stats["changed_paths"]
    protected_touched = [p for p in changed_paths if _is_protected_file(p, protected_paths)]
    protected_rejected = len(protected_touched) > 0

    owns_paths: list[str] = []
    epic_rel = ""
    card_id = ""
    epic_id = ""
    card_uid = resolved_run.get("card_uid") or ""
    if card_info is not None:
        epic_rel = card_info["epic_rel"]
        card_id = card_info["card_id"]
        epic_id = card_info["epic_id"]
        card_uid = card_info["card_uid"]
        raw_owns = card_info["meta"].get("owns_paths")
        if isinstance(raw_owns, (list, tuple, set)):
            owns_paths = [str(x).strip() for x in raw_owns if str(x).strip()]
        elif isinstance(raw_owns, str) and raw_owns.strip():
            owns_paths = [raw_owns.strip()]

    card_meta_in_run: dict[str, Any] = dict(card_info["meta"]) if card_info is not None else {}
    card_body_in_run: str = str(card_info["body"]) if card_info is not None else ""
    if card_info is not None:
        card_rel = f"{epic_rel}/_eos/work/{card_id}.md"
        txt, _ = _read_artifact_text(primary, wt_path=wt_path, head_sha=head_sha, rel_path=card_rel)
        if txt is not None:
            fm, bd = _parse_frontmatter_text(txt)
            if fm:
                card_meta_in_run = fm
                card_body_in_run = bd

    exempt_card_paths: set[str] = set()
    if epic_rel and card_id:
        exempt_card_paths.add(cns_security._normalize_rel_path(f"{epic_rel}/_eos/work/{card_id}.md"))
        exempt_card_paths.add(cns_security._normalize_rel_path(f"{epic_rel}/evidence/verify-{card_id}.log"))

    out_of_scope_files: list[str] = []
    if owns_paths:
        for p in changed_paths:
            if p in protected_touched or p in exempt_card_paths:
                continue
            if not _matches_any_glob(p, owns_paths):
                out_of_scope_files.append(p)

    if protected_rejected:
        owns_discipline = "protected_violation"
    elif out_of_scope_files:
        owns_discipline = "scope_creep"
    else:
        owns_discipline = "clean"

    # Verify receipt inspection
    verify_rel = f"{epic_rel}/evidence/verify-{card_id}.log" if (epic_rel and card_id) else ""
    if not verify_rel and overrides.get("verify_log_path"):
        verify_rel = str(overrides["verify_log_path"])

    verify_info = {
        "present": False,
        "status": "MISSING",
        "verify_passed": False,
        "exit_code": None,
        "duration_s": None,
        "receipt_sha256": "",
        "receipt_parity": False,
    }
    if verify_rel:
        v_txt, v_bytes = _read_artifact_text(primary, wt_path=wt_path, head_sha=head_sha, rel_path=verify_rel)
        verify_info = _parse_verify_receipt(
            v_txt,
            v_bytes,
            card_meta=card_meta_in_run,
            verify_rel_path=verify_rel,
        )

    if "verify_passed" in overrides:
        verify_passed = bool(overrides["verify_passed"])
        verify_info["verify_passed"] = verify_passed
        if verify_passed and verify_info["status"] == "MISSING":
            verify_info["status"] = "PASS"
    else:
        verify_passed = bool(verify_info["verify_passed"])

    if "receipt_parity" in overrides:
        receipt_parity = bool(overrides["receipt_parity"])
    elif verify_info["present"]:
        receipt_parity = bool(verify_info["receipt_parity"])
    else:
        receipt_parity = False

    if protected_rejected:
        verify_passed = False

    # Rewind count
    rewind_count = 0
    if "rewind_count" in overrides and overrides["rewind_count"] is not None:
        rewind_count = max(0, int(overrides["rewind_count"]))
    elif epic_id and card_id:
        attempts = cns_rewind.load_card_attempts(primary, epic_id, card_id)
        if branch:
            matching = [a for a in attempts if str(a.get("branch") or "") == branch]
            rewind_count = len(matching)
        else:
            rewind_count = len(attempts)

    ledger_cost, ledger_rewinds = _lookup_usage_cost(primary, card_uid=card_uid, stack=stack)
    if "rewind_count" not in overrides and rewind_count == 0 and ledger_rewinds > 0:
        rewind_count = ledger_rewinds

    retries = (
        max(0, int(overrides["retries"]))
        if "retries" in overrides and overrides["retries"] is not None
        else _count_history_retries(card_body_in_run)
    )
    if "pass_1st_try" in overrides and overrides["pass_1st_try"] is not None:
        pass_1st_try = bool(overrides["pass_1st_try"]) and verify_passed
    else:
        pass_1st_try = bool(verify_passed and retries == 0 and rewind_count == 0)

    # Skeptic defects (P0, P1, P2)
    skeptic_override = overrides.get("skeptic") if isinstance(overrides.get("skeptic"), Mapping) else {}
    if skeptic_override:
        p0 = max(0, int(skeptic_override.get("p0") or 0))
        p1 = max(0, int(skeptic_override.get("p1") or 0))
        p2 = max(0, int(skeptic_override.get("p2") or 0))
    else:
        p0 = len(protected_touched)
        p1 = 0
        p2 = 0
        if not verify_passed:
            p1 += 1
        if verify_info["present"] and not receipt_parity:
            p0 += 1
        if _UNCHECKED_BOX_RE.search(card_body_in_run):
            p1 += 1
        writer_fam = str(card_meta_in_run.get("writer_model_family") or "").strip().lower()
        auditor_fam = str(card_meta_in_run.get("auditor_model_family") or "").strip().lower()
        if writer_fam and auditor_fam and writer_fam == auditor_fam:
            p2 += 1

    # Wall time
    if runner_duration_s is not None:
        duration_s = round(max(0.0, float(runner_duration_s)), 3)
    elif overrides.get("duration_s") is not None:
        duration_s = round(max(0.0, float(overrides["duration_s"])), 3)
    elif verify_info["duration_s"] is not None:
        duration_s = float(verify_info["duration_s"])
    else:
        t_proc = _run_git(primary, ["log", "-1", "--format=%ct", head_sha])
        b_proc = _run_git(primary, ["log", "-1", "--format=%ct", base_commit])
        if t_proc.returncode == 0 and b_proc.returncode == 0:
            try:
                duration_s = round(max(0.0, float(int(t_proc.stdout.strip()) - int(b_proc.stdout.strip()))), 3)
            except ValueError:
                duration_s = 0.0
        else:
            duration_s = 0.0

    # Cost
    if overrides.get("cost_usd") is not None:
        cost_usd = round(max(0.0, float(overrides["cost_usd"])), 6)
    elif ledger_cost is not None:
        cost_usd = ledger_cost
    else:
        cost_usd = 0.0
    cost_per_verified = cost_usd if (verify_passed and not protected_rejected) else None
    skeptic_total = p0 + p1 + p2
    skeptic_score = 1.0 if skeptic_total == 0 else (0.5 if p0 == 0 and p1 == 0 else 0.0)
    rubric_grade = grade_rubric(
        DEFAULT_BAKEOFF_RUBRIC,
        {
            "protected_clean": not protected_rejected,
            "verify_passed": verify_passed,
            "receipt_parity": receipt_parity,
            "skeptic_clean": skeptic_score,
            "owns_discipline": owns_discipline == "clean",
            "first_try": pass_1st_try,
        },
    )

    return {
        "stack": stack.to_dict(),
        "label": stack.label,
        "billing_mode": stack.billing_mode,
        "branch": branch,
        "head_sha": head_sha,
        "worktree": str(wt_path) if wt_path is not None else None,
        "runner_exit_code": runner_exit_code,
        "runner_timed_out": bool(runner_timed_out),
        "protected_rejected": protected_rejected,
        "protected_paths_touched": protected_touched,
        "verify": {
            "passed": verify_passed,
            "pass_1st_try": pass_1st_try,
            "retries": retries,
            "status": verify_info["status"],
            "receipt_sha256": verify_info["receipt_sha256"],
            "receipt_parity": receipt_parity,
        },
        "skeptic": {
            "p0": p0,
            "p1": p1,
            "p2": p2,
            "total": p0 + p1 + p2,
        },
        "blast_radius": {
            "files_changed": diff_stats["files_changed"],
            "lines_added": diff_stats["lines_added"],
            "lines_deleted": diff_stats["lines_deleted"],
            "churn": diff_stats["churn"],
            "out_of_scope_files": out_of_scope_files,
            "out_of_scope_count": len(out_of_scope_files),
            "owns_paths_discipline": owns_discipline,
        },
        "timing": {
            "duration_s": duration_s,
            "rewind_count": rewind_count,
        },
        "cost": {
            "cost_usd": cost_usd,
            "cost_per_verified_card_usd": cost_per_verified,
            "billing_mode": stack.billing_mode,
        },
        "rubric_grade": rubric_grade,
    }


def _rank_key(grade: dict[str, Any]) -> tuple[Any, ...]:
    v = grade["verify"]
    sk = grade["skeptic"]
    br = grade["blast_radius"]
    tm = grade["timing"]
    co = grade["cost"]
    return (
        0 if not grade["protected_rejected"] else 1,
        0 if v["passed"] else 1,
        0 if v["receipt_parity"] else 1,
        (sk["p0"] * 1000) + (sk["p1"] * 100) + (sk["p2"] * 10),
        br["out_of_scope_count"],
        0 if v["pass_1st_try"] else 1,
        v["retries"] + tm["rewind_count"],
        br["churn"],
        br["files_changed"],
        float(co["cost_usd"]),
        float(tm["duration_s"]),
    )


def _select_winner(grade_a: dict[str, Any], grade_b: dict[str, Any]) -> dict[str, Any]:
    a_ok = bool(grade_a["verify"]["passed"] and not grade_a["protected_rejected"])
    b_ok = bool(grade_b["verify"]["passed"] and not grade_b["protected_rejected"])
    if not a_ok and not b_ok:
        return {
            "winner": "none",
            "winner_label": "No Verified Winner",
            "winner_billing_mode": None,
            "reason": "neither stack produced a clean verified pass without protected-path violations",
        }
    key_a = _rank_key(grade_a)
    key_b = _rank_key(grade_b)
    if key_a < key_b:
        return {
            "winner": "stack_a",
            "winner_label": grade_a["label"],
            "winner_billing_mode": grade_a["billing_mode"],
            "reason": "stack_a outranked stack_b on verification/skeptic/discipline/cost metrics",
        }
    if key_b < key_a:
        return {
            "winner": "stack_b",
            "winner_label": grade_b["label"],
            "winner_billing_mode": grade_b["billing_mode"],
            "reason": "stack_b outranked stack_a on verification/skeptic/discipline/cost metrics",
        }
    return {
        "winner": "tie",
        "winner_label": f"Tie ({grade_a['label']} = {grade_b['label']})",
        "winner_billing_mode": grade_a["billing_mode"],
        "reason": "both stacks scored identically across all 5 metrics",
    }


def _scrub_public_str(raw: Any, *, repo_root: Path | None = None, max_len: int = 160) -> str:
    s = str(raw or "")
    s = _SCRIPT_TAG_RE.sub("", s)
    s = _URL_RE.sub("[URL_STRIPPED]", s)
    s = cns_rewind.strip_host_paths(s)
    s, _ = cns_rewind.redact_secret_text(s)
    s = cns_replay._sanitize_public_text(s, repo_root=repo_root, max_len=max_len)
    s = _SCRIPT_TAG_RE.sub("", s)
    s = _URL_RE.sub("[URL_STRIPPED]", s)
    return s


def _format_duration_short(seconds: float) -> str:
    val = max(0.0, float(seconds or 0.0))
    if val < 60.0:
        return f"{val:.1f}s"
    mins, secs = divmod(int(round(val)), 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours}h {mins}m"
    return f"{mins}m {secs}s"


def render_bakeoff_scorecard_md(
    report: Mapping[str, Any],
    *,
    repo_root: Path | str | None = None,
) -> str:
    """Render a privacy-scrubbed Markdown comparison scorecard for a bake-off report."""
    resolved_root = Path(repo_root).expanduser().resolve() if repo_root is not None else None
    sc = lambda v, n=140: _scrub_public_str(v, repo_root=resolved_root, max_len=n)

    ga = report.get("stack_a") if isinstance(report.get("stack_a"), Mapping) else {}
    gb = report.get("stack_b") if isinstance(report.get("stack_b"), Mapping) else {}
    la = sc(ga.get("label") or "Stack A", 64)
    lb = sc(gb.get("label") or "Stack B", 64)
    card_uid = sc(report.get("card_uid") or "unlinked-card", 80)
    base_sha = sc(str(report.get("base_commit") or "")[:12] or "unknown", 24)
    win_lbl = sc(report.get("winner_label") or report.get("winner") or "none", 80)
    win_mode = sc(report.get("winner_billing_mode") or "", 24)
    win_badge = f"{win_lbl} [{win_mode}]" if win_mode else win_lbl

    def _stack_summary(g: Mapping[str, Any]) -> str:
        st = g.get("stack") if isinstance(g.get("stack"), Mapping) else {}
        return sc(
            f"spec={st.get('spec_model', '?')} / coder={st.get('coder_model', '?')} / "
            f"auditor={st.get('auditor_model', '?')} ({st.get('effort', 'high')}, {g.get('billing_mode', 'api')})",
            140,
        )

    def _verify_cell(g: Mapping[str, Any]) -> str:
        v = g.get("verify") if isinstance(g.get("verify"), Mapping) else {}
        if g.get("protected_rejected"):
            return "REJECTED (protected path)"
        state = "PASS (1st-try)" if v.get("pass_1st_try") else ("PASS" if v.get("passed") else str(v.get("status") or "FAIL"))
        parity = "parity:OK" if v.get("receipt_parity") else "parity:NO"
        return sc(f"{state} · retries={int(v.get('retries') or 0)} · {parity}", 80)

    def _skeptic_cell(g: Mapping[str, Any]) -> str:
        sk = g.get("skeptic") if isinstance(g.get("skeptic"), Mapping) else {}
        return f"P0={int(sk.get('p0') or 0)} / P1={int(sk.get('p1') or 0)} / P2={int(sk.get('p2') or 0)}"

    def _blast_cell(g: Mapping[str, Any]) -> str:
        br = g.get("blast_radius") if isinstance(g.get("blast_radius"), Mapping) else {}
        disc = sc(br.get("owns_paths_discipline") or "clean", 32)
        return (
            f"{int(br.get('files_changed') or 0)} files "
            f"(+{int(br.get('lines_added') or 0)}/-{int(br.get('lines_deleted') or 0)}) · "
            f"oob={int(br.get('out_of_scope_count') or 0)} ({disc})"
        )

    def _time_cell(g: Mapping[str, Any]) -> str:
        tm = g.get("timing") if isinstance(g.get("timing"), Mapping) else {}
        return f"{_format_duration_short(float(tm.get('duration_s') or 0.0))} · {int(tm.get('rewind_count') or 0)} rewinds"

    def _cost_cell(g: Mapping[str, Any]) -> str:
        co = g.get("cost") if isinstance(g.get("cost"), Mapping) else {}
        mode = sc(co.get("billing_mode") or g.get("billing_mode") or "api", 20)
        cpv = co.get("cost_per_verified_card_usd")
        val = f"${float(cpv):.4f}" if cpv is not None else f"${float(co.get('cost_usd') or 0.0):.4f} (unverified)"
        return f"{val} [{mode}]"

    lines = [
        f"# EOS Bake-Off Scorecard — {card_uid}",
        "",
        f"- **Base Commit:** `{base_sha}`",
        f"- **Winner:** **{win_badge}**",
        f"- **Stack A ({la}):** `{_stack_summary(ga)}`",
        f"- **Stack B ({lb}):** `{_stack_summary(gb)}`",
        "",
        f"| Metric | {la} | {lb} |",
        "| :--- | :--- | :--- |",
        f"| 1. `eos verify` Gate | {_verify_cell(ga)} | {_verify_cell(gb)} |",
        f"| 2. Cross-Model Skeptic | {_skeptic_cell(ga)} | {_skeptic_cell(gb)} |",
        f"| 3. Blast Radius & `owns_paths` | {_blast_cell(ga)} | {_blast_cell(gb)} |",
        f"| 4. Wall Time & Rewinds | {_time_cell(ga)} | {_time_cell(gb)} |",
        f"| 5. Cost / Verified Card | {_cost_cell(ga)} | {_cost_cell(gb)} |",
        "",
    ]
    md_out = "\n".join(lines)
    violations = cns_site.check_public_secret_hygiene(md_out, repo_root=resolved_root)
    if violations:
        raise cns_site.PublicExportHygieneError(
            "Refusing to emit bake-off Markdown scorecard: " + "; ".join(violations)
        )
    return md_out


def render_bakeoff_scorecard_svg(
    report: Mapping[str, Any],
    *,
    repo_root: Path | str | None = None,
) -> str:
    """Render a privacy-scrubbed dark-mode ``1200x630`` SVG scorecard for a bake-off report."""
    resolved_root = Path(repo_root).expanduser().resolve() if repo_root is not None else None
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
        "danger": "#f87171",
        "purple": "#a78bfa",
        "cyan": "#22d3ee",
    }

    def _x(val: Any, max_len: int = 96) -> str:
        cleaned = _scrub_public_str(val, repo_root=resolved_root, max_len=max_len)
        return _xml_escape(cleaned, {"'": "&apos;", '"': "&quot;"})

    ga = report.get("stack_a") if isinstance(report.get("stack_a"), Mapping) else {}
    gb = report.get("stack_b") if isinstance(report.get("stack_b"), Mapping) else {}
    sa = ga.get("stack") if isinstance(ga.get("stack"), Mapping) else {}
    sb = gb.get("stack") if isinstance(gb.get("stack"), Mapping) else {}

    card_uid = str(report.get("card_uid") or "unlinked-card")
    base_short = str(report.get("base_commit") or "")[:12] or "unknown"
    winner = str(report.get("winner") or "none")
    win_lbl = str(report.get("winner_label") or "No Verified Winner")
    win_mode = str(report.get("winner_billing_mode") or "")
    win_pill_txt = f"WINNER: {win_lbl} ({win_mode})" if win_mode else f"WINNER: {win_lbl}"
    win_color = pal["ok"] if winner in ("stack_a", "stack_b") else (pal["warn"] if winner == "tie" else pal["danger"])

    sans = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Roboto, Helvetica, Arial, sans-serif"
    mono = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

    def _fmt_verify(g: Mapping[str, Any]) -> tuple[str, str]:
        if g.get("protected_rejected"):
            return ("REJECTED (protected path)", pal["danger"])
        v = g.get("verify") if isinstance(g.get("verify"), Mapping) else {}
        if v.get("pass_1st_try"):
            tag = "PASS 1st-try"
            col = pal["ok"]
        elif v.get("passed"):
            tag = f"PASS ({int(v.get('retries') or 0)} retries)"
            col = pal["cyan"]
        else:
            tag = f"{str(v.get('status') or 'FAIL')}"
            col = pal["danger"]
        parity = "SHA OK" if v.get("receipt_parity") else "NO PARITY"
        return (f"{tag} · {parity}", col)

    def _fmt_skeptic(g: Mapping[str, Any]) -> tuple[str, str]:
        sk = g.get("skeptic") if isinstance(g.get("skeptic"), Mapping) else {}
        p0, p1, p2 = int(sk.get("p0") or 0), int(sk.get("p1") or 0), int(sk.get("p2") or 0)
        col = pal["danger"] if p0 > 0 else (pal["warn"] if p1 > 0 else pal["ok"])
        return (f"P0:{p0}  P1:{p1}  P2:{p2}", col)

    def _fmt_blast(g: Mapping[str, Any]) -> tuple[str, str]:
        br = g.get("blast_radius") if isinstance(g.get("blast_radius"), Mapping) else {}
        disc = str(br.get("owns_paths_discipline") or "clean")
        col = pal["danger"] if disc == "protected_violation" else (pal["warn"] if disc == "scope_creep" else pal["ok"])
        txt = (
            f"{int(br.get('files_changed') or 0)} files "
            f"(+{int(br.get('lines_added') or 0)}/-{int(br.get('lines_deleted') or 0)}) · {disc}"
        )
        return (txt, col)

    def _fmt_time(g: Mapping[str, Any]) -> tuple[str, str]:
        tm = g.get("timing") if isinstance(g.get("timing"), Mapping) else {}
        rw = int(tm.get("rewind_count") or 0)
        col = pal["ok"] if rw == 0 else pal["warn"]
        return (f"{_format_duration_short(float(tm.get('duration_s') or 0.0))} · {rw} rewinds", col)

    def _fmt_cost(g: Mapping[str, Any]) -> tuple[str, str]:
        co = g.get("cost") if isinstance(g.get("cost"), Mapping) else {}
        mode = str(co.get("billing_mode") or g.get("billing_mode") or "api")
        cpv = co.get("cost_per_verified_card_usd")
        if cpv is not None:
            return (f"${float(cpv):.4f} [{mode}]", pal["ok"])
        return (f"${float(co.get('cost_usd') or 0.0):.4f} unverified [{mode}]", pal["muted"])

    metrics_rows = [
        ("1. EOS VERIFY GATE", _fmt_verify(ga), _fmt_verify(gb)),
        ("2. CROSS-MODEL SKEPTIC", _fmt_skeptic(ga), _fmt_skeptic(gb)),
        ("3. BLAST RADIUS & OWNS_PATHS", _fmt_blast(ga), _fmt_blast(gb)),
        ("4. WALL TIME & REWINDS", _fmt_time(ga), _fmt_time(gb)),
        ("5. COST / VERIFIED CARD", _fmt_cost(ga), _fmt_cost(gb)),
    ]

    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630" role="img" aria-label="EOS Bake-Off Scorecard for {_x(card_uid, 60)}">',
        f'<rect x="0" y="0" width="1200" height="630" fill="{pal["bg"]}" />',
        f'<rect x="24" y="24" width="1152" height="582" rx="18" fill="{pal["surface"]}" stroke="{pal["border"]}" stroke-width="1.5" />',
        # Header badge + version
        f'<rect x="52" y="48" width="212" height="28" rx="14" fill="{pal["elevated"]}" stroke="{pal["accent"]}" stroke-width="1" />',
        f'<text x="158" y="66" text-anchor="middle" fill="{pal["accent"]}" font-family="{mono}" font-size="11.5" font-weight="700">EOS ROLE-STACK BAKE-OFF</text>',
        f'<rect x="580" y="46" width="384" height="32" rx="16" fill="{pal["elevated"]}" stroke="{win_color}" stroke-width="1.2" />',
        f'<text x="772" y="66" text-anchor="middle" fill="{win_color}" font-family="{mono}" font-size="11.5" font-weight="700">{_x(win_pill_txt, 46)}</text>',
        f'<text x="1148" y="66" text-anchor="end" fill="{pal["muted"]}" font-family="{mono}" font-size="11.5">EOS v{_x(CNS_VERSION, 16)}</text>',
        # Card title & base SHA
        f'<text x="52" y="112" fill="{pal["text"]}" font-family="{sans}" font-size="26" font-weight="800">Card: {_x(card_uid, 56)}</text>',
        f'<text x="1148" y="110" text-anchor="end" fill="{pal["muted"]}" font-family="{mono}" font-size="13">base_commit: {_x(base_short, 16)}</text>',
    ]

    # Stack A & Stack B header cards
    for col_x, tag, g, st, is_win in (
        (52, "STACK A", ga, sa, winner == "stack_a"),
        (612, "STACK B", gb, sb, winner == "stack_b"),
    ):
        border_col = pal["ok"] if is_win else pal["border"]
        mode_txt = str(g.get("billing_mode") or st.get("billing_mode") or "api")
        lbl_txt = str(g.get("label") or tag)
        roles_txt = (
            f"spec:{st.get('spec_model', '?')} · coder:{st.get('coder_model', '?')} · "
            f"auditor:{st.get('auditor_model', '?')} ({st.get('effort', 'high')})"
        )
        parts.extend(
            [
                f'<rect x="{col_x}" y="132" width="536" height="82" rx="12" fill="{pal["elevated"]}" stroke="{border_col}" stroke-width="1.5" />',
                f'<text x="{col_x + 18}" y="156" fill="{pal["accent"]}" font-family="{mono}" font-size="11" font-weight="700">{_x(tag, 16)}</text>',
                f'<rect x="{col_x + 430}" y="140" width="90" height="22" rx="11" fill="{pal["surface"]}" stroke="{pal["border"]}" stroke-width="1" />',
                f'<text x="{col_x + 475}" y="155" text-anchor="middle" fill="{pal["cyan"]}" font-family="{mono}" font-size="10.5" font-weight="700">{_x(mode_txt, 14)}</text>',
                f'<text x="{col_x + 18}" y="182" fill="{pal["text"]}" font-family="{sans}" font-size="19" font-weight="800">{_x(lbl_txt, 40)}</text>',
                f'<text x="{col_x + 18}" y="203" fill="{pal["muted"]}" font-family="{mono}" font-size="11">{_x(roles_txt, 66)}</text>',
            ]
        )

    # 5 side-by-side metric rows
    row_y = 232
    row_h = 64
    row_gap = 10
    for m_label, (val_a, col_a), (val_b, col_b) in metrics_rows:
        parts.extend(
            [
                f'<rect x="52" y="{row_y}" width="1096" height="{row_h}" rx="10" fill="{pal["elevated"]}" stroke="{pal["border"]}" stroke-width="1" />',
                f'<text x="72" y="{row_y + 37}" fill="{pal["muted"]}" font-family="{mono}" font-size="11.5" font-weight="700">{_x(m_label, 34)}</text>',
                f'<line x1="336" y1="{row_y + 12}" x2="336" y2="{row_y + row_h - 12}" stroke="{pal["border"]}" stroke-width="1" />',
                f'<text x="356" y="{row_y + 38}" fill="{col_a}" font-family="{mono}" font-size="14" font-weight="700">{_x(val_a, 44)}</text>',
                f'<line x1="742" y1="{row_y + 12}" x2="742" y2="{row_y + row_h - 12}" stroke="{pal["border"]}" stroke-width="1" />',
                f'<text x="762" y="{row_y + 38}" fill="{col_b}" font-family="{mono}" font-size="14" font-weight="700">{_x(val_b, 44)}</text>',
            ]
        )
        row_y += row_h + row_gap

    parts.append("</svg>")
    svg_out = "\n".join(parts)

    violations = cns_site.check_public_secret_hygiene(svg_out, repo_root=resolved_root)
    if violations:
        raise cns_site.PublicExportHygieneError(
            "Refusing to emit bake-off SVG scorecard: " + "; ".join(violations)
        )
    return svg_out


def _bakeoffs_dir(primary: Path) -> Path:
    cns_local = _resolve_safe_local_dir(primary)
    if cns_local.exists() and not _realpath_path(cns_local).is_relative_to(primary):
        raise BakeoffError(f"{cns_local.name} escapes repository root: {cns_local}")
    bdir = cns_local / "bakeoffs"
    if bdir.is_symlink():
        raise BakeoffError(f"Refusing symlinked bakeoffs directory: {bdir}")
    if bdir.exists() and not _realpath_path(bdir).is_relative_to(primary):
        raise BakeoffError(f"{cns_local.name}/bakeoffs escapes repository root: {bdir}")
    return bdir


def _save_bakeoff_report(primary: Path, report: dict[str, Any]) -> Path:
    bakeoff_id = str(report.get("bakeoff_id") or "").strip()
    if not bakeoff_id or not _SAFE_ID_RE.fullmatch(bakeoff_id):
        raise BakeoffError(f"Invalid bakeoff_id: {bakeoff_id!r}")
    bdir = _bakeoffs_dir(primary)
    bdir.mkdir(parents=True, exist_ok=True)
    target = bdir / f"{bakeoff_id}.json"
    if target.is_symlink():
        raise BakeoffError(f"Refusing symlinked bake-off report target: {target}")
    if target.exists() and not _realpath_path(target).is_relative_to(_realpath_path(bdir)):
        raise BakeoffError(f"Bake-off report resolves outside .eos-local/bakeoffs: {target}")
    atomic_write_json(target, report, mode=0o600)
    return target


def list_bakeoff_reports(repo_root: Path | str, *, limit: int = 20) -> list[dict[str, Any]]:
    """List saved bake-off reports from ``.eos-local/bakeoffs/`` safely with ``O_NOFOLLOW``."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    bdir = _bakeoffs_dir(primary)
    if not bdir.is_dir():
        return []
    resolved_bdir = _realpath_path(bdir)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    reports: list[tuple[str, float, dict[str, Any]]] = []
    for entry in sorted(resolved_bdir.iterdir()):
        if not entry.name.endswith(".json") or entry.is_symlink() or not entry.is_file():
            continue
        res_entry = _realpath_path(entry)
        if not res_entry.is_relative_to(resolved_bdir):
            continue
        try:
            fd = os.open(str(res_entry), flags)
            with os.fdopen(fd, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(loaded, dict):
            continue
        try:
            mtime = res_entry.stat().st_mtime
        except OSError:
            mtime = 0.0
        created_at = str(loaded.get("created_at") or "")
        reports.append((created_at, mtime, loaded))

    reports.sort(key=lambda item: (item[0], item[1]), reverse=True)
    max_items = max(0, int(limit))
    return [item[2] for item in reports[:max_items]]


def compare_bakeoff_runs(
    repo_root: Path | str,
    run_a: str | Path | Mapping[str, Any],
    run_b: str | Path | Mapping[str, Any],
    *,
    card_uid: str | None = None,
    epic: str | Path | None = None,
    stack_a: RoleStackSpec | Mapping[str, Any] | str | None = None,
    stack_b: RoleStackSpec | Mapping[str, Any] | str | None = None,
    base_commit: str | None = None,
    save_report: bool = True,
) -> dict[str, Any]:
    """Mode 1 (Zero-Runner ``eos bakeoff compare``): grade two worktrees/branches at shared base SHA."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    if cns_worktree.resolve_git_common_dir(primary) is None:
        raise BakeoffError(f"Repository {primary} is not a Git repository")

    resolved_a = _resolve_run_target(primary, run_a, default_label="stack-a", explicit_stack=stack_a)
    resolved_b = _resolve_run_target(primary, run_b, default_label="stack-b", explicit_stack=stack_b)

    uid_a = resolved_a.get("card_uid")
    uid_b = resolved_b.get("card_uid")
    if card_uid and uid_a and card_uid != uid_a:
        raise BakeoffError(f"run_a belongs to card {uid_a!r}, expected {card_uid!r}")
    if card_uid and uid_b and card_uid != uid_b:
        raise BakeoffError(f"run_b belongs to card {uid_b!r}, expected {card_uid!r}")
    if uid_a and uid_b and uid_a != uid_b:
        raise BakeoffError(f"Runs belong to different cards ({uid_a!r} != {uid_b!r})")

    eff_card_uid = str(card_uid or uid_a or uid_b or "").strip() or None
    card_info = _try_resolve_card_optional(primary, eff_card_uid, epic=epic)
    if card_info is not None:
        eff_card_uid = card_info["card_uid"]

    shared_base = _resolve_shared_base_commit(
        primary,
        resolved_a,
        resolved_b,
        explicit_base_commit=base_commit,
    )

    cfg = cns_config.load_repo_config(repo_root=primary)
    protected_paths = cns_config.get_protected_paths(cfg)

    grade_a = _grade_bakeoff_attempt(
        primary,
        resolved_run=resolved_a,
        base_commit=shared_base,
        card_info=card_info,
        protected_paths=protected_paths,
    )
    grade_b = _grade_bakeoff_attempt(
        primary,
        resolved_run=resolved_b,
        base_commit=shared_base,
        card_info=card_info,
        protected_paths=protected_paths,
    )

    win = _select_winner(grade_a, grade_b)
    bakeoff_id = f"bo-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
    report: dict[str, Any] = {
        "version": 1,
        "bakeoff_id": bakeoff_id,
        "mode": "compare",
        "created_at": _utc_iso(),
        "card_uid": eff_card_uid,
        "card_is_private": bool(card_info["card_is_private"]) if card_info is not None else False,
        "base_commit": shared_base,
        "stack_a": grade_a,
        "stack_b": grade_b,
        **win,
    }
    report["scorecard_md"] = render_bakeoff_scorecard_md(report, repo_root=primary)
    report["scorecard_svg"] = render_bakeoff_scorecard_svg(report, repo_root=primary)

    if save_report:
        report_path = _save_bakeoff_report(primary, report)
        report["report_path"] = str(report_path)
    else:
        report["report_path"] = None
    return report


def _execute_stack_command(
    wt_path: Path,
    command: tuple[str, ...],
    env: dict[str, str],
    *,
    timeout_s: float,
) -> tuple[int, float, bool]:
    start = time.monotonic()
    try:
        proc = subprocess.run(
            list(command),
            cwd=str(wt_path),
            env=env,
            shell=False,
            start_new_session=True,
            timeout=timeout_s,
            capture_output=True,
            text=True,
            check=False,
        )
        return proc.returncode, round(time.monotonic() - start, 3), False
    except subprocess.TimeoutExpired:
        return 124, round(time.monotonic() - start, 3), True


def run_bakeoff(
    repo_root: Path | str,
    card_id: str,
    stack_a: RoleStackSpec | Mapping[str, Any] | str,
    stack_b: RoleStackSpec | Mapping[str, Any] | str,
    *,
    epic: str | Path | None = None,
    base_ref: str = "HEAD",
    timeout_s: float = DEFAULT_TIMEOUT_SECONDS,
    push_or_automerge_requested: bool = False,
    actor_class: str = "solo",
    is_sandboxed: bool = True,
    accept_remote_flag: bool = False,
    save_report: bool = True,
    source_env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Mode 2 (Lean Sequential ``eos bakeoff run``): spawn isolated worktrees and run two stacks."""
    primary = cns_worktree.resolve_primary_repo_root(repo_root)
    if cns_worktree.resolve_git_common_dir(primary) is None:
        raise BakeoffError(f"Repository {primary} is not a Git repository")

    spec_a = parse_stack_spec(stack_a)
    spec_b = parse_stack_spec(stack_b)
    if not spec_a.command:
        raise BakeoffError("stack_a must define a non-empty command argv list for run mode")
    if not spec_b.command:
        raise BakeoffError("stack_b must define a non-empty command argv list for run mode")

    eff_timeout = float(timeout_s)
    if eff_timeout <= 0.0:
        raise BakeoffError(f"timeout_s must be > 0 (got {timeout_s!r})")

    card_info = _resolve_card_target(primary, card_id, epic=epic)
    preflight = _run_preflight_security(
        primary,
        card_info,
        any_external_runner=bool(spec_a.runner_is_external or spec_b.runner_is_external),
        push_or_automerge_requested=push_or_automerge_requested,
        actor_class=actor_class,
        is_sandboxed=is_sandboxed,
        accept_remote_flag=accept_remote_flag,
    )

    base_commit = _resolve_git_commit(primary, base_ref)
    run_uid = uuid.uuid4().hex[:8]
    epic_id = card_info["epic_id"]
    pure_cid = card_info["card_id"]
    card_uid = card_info["card_uid"]

    wt_a_info = cns_worktree.spawn_worktree(
        primary,
        epic_id,
        f"{pure_cid}-bo-{run_uid}-a",
        epoch=1,
        base_ref=base_commit,
        card_uid=card_uid,
        sync_allowlist=True,
    )
    wt_b_info = cns_worktree.spawn_worktree(
        primary,
        epic_id,
        f"{pure_cid}-bo-{run_uid}-b",
        epoch=1,
        base_ref=base_commit,
        card_uid=card_uid,
        sync_allowlist=True,
    )

    wt_a_path = Path(wt_a_info["worktree"])
    wt_b_path = Path(wt_b_info["worktree"])

    env_a = build_bakeoff_runner_env(primary, wt_a_path, spec_a, source_env=source_env, sync_allowlist=False)
    rc_a, dur_a, to_a = _execute_stack_command(wt_a_path, spec_a.command, env_a, timeout_s=eff_timeout)

    env_b = build_bakeoff_runner_env(primary, wt_b_path, spec_b, source_env=source_env, sync_allowlist=False)
    rc_b, dur_b, to_b = _execute_stack_command(wt_b_path, spec_b.command, env_b, timeout_s=eff_timeout)

    head_a = _resolve_git_commit(wt_a_path, "HEAD")
    head_b = _resolve_git_commit(wt_b_path, "HEAD")

    resolved_a = {
        "wt_path": wt_a_path,
        "branch": wt_a_info["branch"],
        "head_sha": head_a,
        "forked_from_commit": base_commit,
        "card_uid": card_uid,
        "stack": spec_a,
        "overrides": {},
    }
    resolved_b = {
        "wt_path": wt_b_path,
        "branch": wt_b_info["branch"],
        "head_sha": head_b,
        "forked_from_commit": base_commit,
        "card_uid": card_uid,
        "stack": spec_b,
        "overrides": {},
    }

    protected_paths = preflight["protected_paths"]
    grade_a = _grade_bakeoff_attempt(
        primary,
        resolved_run=resolved_a,
        base_commit=base_commit,
        card_info=card_info,
        protected_paths=protected_paths,
        runner_duration_s=dur_a,
        runner_exit_code=rc_a,
        runner_timed_out=to_a,
    )
    grade_b = _grade_bakeoff_attempt(
        primary,
        resolved_run=resolved_b,
        base_commit=base_commit,
        card_info=card_info,
        protected_paths=protected_paths,
        runner_duration_s=dur_b,
        runner_exit_code=rc_b,
        runner_timed_out=to_b,
    )

    win = _select_winner(grade_a, grade_b)
    bakeoff_id = f"bo-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{run_uid}"
    report: dict[str, Any] = {
        "version": 1,
        "bakeoff_id": bakeoff_id,
        "mode": "run",
        "created_at": _utc_iso(),
        "card_uid": card_uid,
        "card_is_private": bool(card_info["card_is_private"]),
        "base_commit": base_commit,
        "dispatch_decision": preflight["dispatch_decision"],
        "zero_trust_decision": preflight["zero_trust_decision"],
        "stack_a": grade_a,
        "stack_b": grade_b,
        **win,
    }
    report["scorecard_md"] = render_bakeoff_scorecard_md(report, repo_root=primary)
    report["scorecard_svg"] = render_bakeoff_scorecard_svg(report, repo_root=primary)

    if save_report:
        report_path = _save_bakeoff_report(primary, report)
        report["report_path"] = str(report_path)
    else:
        report["report_path"] = None
    return report


__all__ = [
    "BAKEOFF_DISPATCH_GATE_DECISIONS",
    "BAKEOFF_STORAGE_REL",
    "BakeoffError",
    "DEFAULT_BAKEOFF_RUBRIC",
    "DEFAULT_TIMEOUT_SECONDS",
    "MINIMAL_SAFE_PATH",
    "RoleStackSpec",
    "RubricCriterion",
    "RubricError",
    "RubricSpec",
    "VALID_BILLING_MODES",
    "VALID_EFFORTS",
    "build_bakeoff_runner_env",
    "compare_bakeoff_runs",
    "evaluate_bakeoff_dispatch_gate",
    "grade_rubric",
    "list_bakeoff_reports",
    "load_rubric_spec",
    "parse_stack_spec",
    "render_bakeoff_scorecard_md",
    "render_bakeoff_scorecard_svg",
    "run_bakeoff",
]
