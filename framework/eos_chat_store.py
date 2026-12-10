"""Rolling Phased Chat Archive & Multi-Provider Settings for the EOS Dashboard.

Design goals:
- Zero external dependencies (Python stdlib only).
- Model-agnostic: defaults to ``local`` ($0 offline deterministic EOS engine) so no
  user is ever forced to have Gemini or any cloud API key. Supports Ollama, LM Studio,
  OpenRouter, OpenAI / OpenAI-compatible endpoints, Anthropic, and Google Gemini via
  a clean Dashboard Settings panel.
- Zero-leak secrets: settings files persist only the *environment variable name*
  (e.g. ``OPENROUTER_API_KEY``), never raw API keys, and live outside Git
  (``~/.eos/settings.json`` for global defaults + optional per-repo override in
  gitignored ``<repo>/.eos-chat/settings.json``).
- Never runs out of context: chat turns are persisted per repo in gitignored
  ``<repo>/.eos-chat/sessions/phase-NNN.jsonl``. When a phase approaches its soft
  token budget (or when the user clicks ``+ New Phase``), EOS seals the phase, writes
  a compact ``phase-NNN.summary.md`` handoff capsule, and opens ``phase-(N+1)``
  carrying forward only the rolling summary plus searchable retrieval across all
  prior phases.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

try:
    import fcntl as _fcntl
except ImportError:  # pragma: no cover - Windows fallback
    _fcntl = None

from _atomic import atomic_write_text

SAFE_PHASE_ID_RE = re.compile(r"^phase-\d{3,6}$")
SAFE_ENV_VAR_RE = re.compile(r"^[A-Z][A-Z0-9_]{0,63}$")
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

PROVIDER_CATALOG: list[dict[str, Any]] = [
    {
        "id": "local",
        "label": "Built-In Commands Only ($0, No AI)",
        "kind": "local",
        "default_base_url": "",
        "default_model": "eos-local",
        "default_api_key_env": "",
        "requires_key": False,
        "local_detect": False,
        "supports_reasoning": False,
        "supports_streaming": False,
        "notes": "Zero API keys, zero AI inference: explicit /commands and structured repo lookup only. Choose Ollama/LM Studio ($0 local LLM) or a cloud provider for natural-language reasoning and prose drafting.",
    },
    {
        "id": "ollama",
        "label": "Ollama (Local Models, $0)",
        "kind": "openai_compat",
        "default_base_url": "http://127.0.0.1:11434/v1",
        "default_model": "qwen2.5:14b",
        "default_api_key_env": "",
        "requires_key": False,
        "local_detect": True,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Connects to local Ollama OpenAI-compatible server on 127.0.0.1:11434.",
    },
    {
        "id": "lmstudio",
        "label": "LM Studio (Local Models, $0)",
        "kind": "openai_compat",
        "default_base_url": "http://127.0.0.1:1234/v1",
        "default_model": "local-model",
        "default_api_key_env": "",
        "requires_key": False,
        "local_detect": True,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Connects to local LM Studio OpenAI-compatible server on 127.0.0.1:1234.",
    },
    {
        "id": "openrouter",
        "label": "OpenRouter (Any Model)",
        "kind": "openai_compat",
        "default_base_url": "https://openrouter.ai/api/v1",
        "default_model": "openai/gpt-4.1-mini",
        "default_api_key_env": "OPENROUTER_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Route to any OpenRouter model slug (e.g. anthropic/claude-sonnet-4, google/gemini-2.5-flash, openai/gpt-4.1-mini).",
    },
    {
        "id": "openai",
        "label": "OpenAI",
        "kind": "openai_compat",
        "default_base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4.1-mini",
        "default_api_key_env": "OPENAI_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Standard OpenAI Chat Completions API.",
    },
    {
        "id": "anthropic",
        "label": "Anthropic Claude",
        "kind": "anthropic",
        "default_base_url": "https://api.anthropic.com/v1",
        "default_model": "claude-sonnet-4-20250514",
        "default_api_key_env": "ANTHROPIC_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Anthropic Messages API.",
    },
    {
        "id": "gemini",
        "label": "Google Gemini API",
        "kind": "gemini",
        "default_base_url": "https://generativelanguage.googleapis.com/v1beta",
        "default_model": "gemini-2.5-flash",
        "default_api_key_env": "GEMINI_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Google Gemini REST API (Paid Tier recommended).",
    },
    {
        "id": "deepseek",
        "label": "DeepSeek",
        "kind": "openai_compat",
        "default_base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "default_api_key_env": "DEEPSEEK_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "DeepSeek OpenAI-compatible API (deepseek-chat, deepseek-reasoner).",
    },
    {
        "id": "xai",
        "label": "xAI / Grok",
        "kind": "openai_compat",
        "default_base_url": "https://api.x.ai/v1",
        "default_model": "grok-3-mini",
        "default_api_key_env": "XAI_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "xAI Grok OpenAI-compatible API (grok-3-mini, grok-3).",
    },
    {
        "id": "groq",
        "label": "Groq",
        "kind": "openai_compat",
        "default_base_url": "https://api.groq.com/openai/v1",
        "default_model": "llama-3.3-70b-versatile",
        "default_api_key_env": "GROQ_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Groq fast inference OpenAI-compatible API (llama-3.3-70b-versatile).",
    },
    {
        "id": "mistral",
        "label": "Mistral",
        "kind": "openai_compat",
        "default_base_url": "https://api.mistral.ai/v1",
        "default_model": "mistral-small-latest",
        "default_api_key_env": "MISTRAL_API_KEY",
        "requires_key": True,
        "local_detect": False,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Mistral AI OpenAI-compatible API (mistral-small-latest, mistral-large-latest).",
    },
    {
        "id": "openai_compat",
        "label": "Custom OpenAI-Compatible",
        "kind": "openai_compat",
        "default_base_url": "http://127.0.0.1:8000/v1",
        "default_model": "custom-model",
        "default_api_key_env": "EOS_CUSTOM_API_KEY",
        "requires_key": False,
        "local_detect": True,
        "supports_reasoning": True,
        "supports_streaming": True,
        "notes": "Any vLLM, LiteLLM, Together, Fireworks, or self-hosted /v1/chat/completions server.",
    },
]

PROVIDER_MAP: dict[str, dict[str, Any]] = {p["id"]: p for p in PROVIDER_CATALOG}

DEFAULT_SETTINGS: dict[str, Any] = {
    "provider": "local",
    "model": "eos-local",
    "base_url": "",
    "api_key_env": "",
    "context_budget_tokens": 16000,
    "auto_rollover_ratio": 0.80,
    "local_slash_fast_path": True,
}

# Approximate token cost of the compact grounded EOS snapshot + system prompt per turn
BASELINE_CONTEXT_TOKENS = 1800

_STOPWORDS = frozenset({
    "the", "and", "for", "with", "what", "show", "find", "list", "about",
    "this", "that", "are", "can", "you", "have", "from", "they", "them",
    "your", "our", "into", "when", "where", "which", "would", "should",
    "could", "there", "their", "then", "than", "just", "also", "more",
    "please", "help", "make", "done", "card", "cards", "epic", "epics",
})


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def estimate_tokens(text: str) -> int:
    """Fast, deterministic token estimate (~4 chars/token + framing overhead)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4) + 12


def _global_settings_path() -> Path:
    override = os.environ.get("EOS_GLOBAL_SETTINGS_PATH", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".eos" / "settings.json").resolve()


def _resolve_chat_repo_root(repo_root: Path | str) -> Path:
    """Resolve the primary Git checkout root via ``eos_board`` with safe non-Git fallback."""
    resolved = Path(repo_root).expanduser().resolve()
    try:
        import eos_board

        return eos_board.resolve_primary_repo_root(resolved)
    except Exception:
        return resolved


def _repo_chat_dir(repo_root: Path | str) -> Path:
    return _resolve_chat_repo_root(repo_root) / ".eos-chat"


def _repo_settings_path(repo_root: Path | str) -> Path:
    return _repo_chat_dir(repo_root) / "settings.json"


_CHAT_LOCK_GUARD = threading.Lock()
_CHAT_THREAD_LOCKS: dict[Path, threading.RLock] = {}
_CHAT_THREAD_STATE = threading.local()


@contextlib.contextmanager
def _chat_lock_dir(chat_dir: Path) -> Iterator[Path]:
    """Acquire advisory POSIX ``flock`` on ``<chat_dir>/.chat.lock`` (re-entrant per thread)."""
    resolved_dir = chat_dir.expanduser().resolve()
    resolved_dir.mkdir(parents=True, exist_ok=True)
    held: set[Path] | None = getattr(_CHAT_THREAD_STATE, "held_dirs", None)
    if held is None:
        held = set()
        _CHAT_THREAD_STATE.held_dirs = held
    if resolved_dir in held:
        yield resolved_dir
        return
    with _CHAT_LOCK_GUARD:
        rlock = _CHAT_THREAD_LOCKS.get(resolved_dir)
        if rlock is None:
            rlock = threading.RLock()
            _CHAT_THREAD_LOCKS[resolved_dir] = rlock
    lock_file = resolved_dir / ".chat.lock"
    with rlock:
        with lock_file.open("a+", encoding="utf-8") as fh:
            if _fcntl is not None:
                _fcntl.flock(fh.fileno(), _fcntl.LOCK_EX)
            held.add(resolved_dir)
            try:
                yield resolved_dir
            finally:
                held.discard(resolved_dir)
                if _fcntl is not None:
                    _fcntl.flock(fh.fileno(), _fcntl.LOCK_UN)


def chat_lock(repo_root: Path | str) -> contextlib.AbstractContextManager[Path]:
    """Acquire advisory POSIX ``flock`` on ``<primary-repo>/.eos-chat/.chat.lock``."""
    return _chat_lock_dir(_repo_chat_dir(repo_root))


def _read_json_file(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_secure_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def _sanitize_settings(raw: dict[str, Any]) -> dict[str, Any]:
    provider = str(raw.get("provider") or "local").strip().lower()
    if provider not in PROVIDER_MAP:
        provider = "local"
    spec = PROVIDER_MAP[provider]

    model = str(raw.get("model") or spec["default_model"]).strip()[:160] or spec["default_model"]
    base_url = str(raw.get("base_url") if "base_url" in raw else spec["default_base_url"]).strip()[:300]
    if base_url:
        parsed = urllib.parse.urlsplit(base_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"Invalid base_url: {base_url!r} (must start with http:// or https://)")
        base_url = base_url.rstrip("/")

    api_key_env = str(raw.get("api_key_env") if "api_key_env" in raw else spec["default_api_key_env"]).strip()
    if api_key_env and not SAFE_ENV_VAR_RE.fullmatch(api_key_env):
        raise ValueError(
            "api_key_env must be an environment variable name (e.g. OPENROUTER_API_KEY), never a raw secret."
        )

    try:
        budget = int(raw.get("context_budget_tokens", DEFAULT_SETTINGS["context_budget_tokens"]))
    except (TypeError, ValueError):
        budget = DEFAULT_SETTINGS["context_budget_tokens"]
    budget = max(4000, min(budget, 128000))

    try:
        ratio = float(raw.get("auto_rollover_ratio", DEFAULT_SETTINGS["auto_rollover_ratio"]))
    except (TypeError, ValueError):
        ratio = DEFAULT_SETTINGS["auto_rollover_ratio"]
    ratio = round(max(0.50, min(ratio, 0.95)), 2)

    raw_fast_path = raw.get("local_slash_fast_path", DEFAULT_SETTINGS["local_slash_fast_path"])
    if isinstance(raw_fast_path, bool):
        local_slash_fast_path = raw_fast_path
    elif isinstance(raw_fast_path, str):
        local_slash_fast_path = raw_fast_path.strip().lower() not in ("0", "false", "no", "off")
    else:
        local_slash_fast_path = bool(raw_fast_path)

    return {
        "provider": provider,
        "model": model,
        "base_url": base_url,
        "api_key_env": api_key_env,
        "context_budget_tokens": budget,
        "auto_rollover_ratio": ratio,
        "local_slash_fast_path": local_slash_fast_path,
    }


def load_settings(repo_root: Path | str) -> dict[str, Any]:
    """Load effective chat settings (defaults <- global ~/.eos/settings.json <- repo override <- env)."""
    global_path = _global_settings_path()
    repo_path = _repo_settings_path(repo_root)
    global_raw = _read_json_file(global_path)
    repo_raw = _read_json_file(repo_path)

    merged: dict[str, Any] = dict(DEFAULT_SETTINGS)
    source = "default"
    if global_raw:
        merged.update(global_raw)
        source = "global"
    if repo_raw:
        merged.update(repo_raw)
        source = "repo"

    # Explicit environment overrides (highest precedence when explicitly set)
    env_provider = os.environ.get("EOS_CHAT_PROVIDER", "").strip().lower()
    env_model = os.environ.get("EOS_CHAT_MODEL", "").strip()
    env_base = os.environ.get("EOS_CHAT_BASE_URL", "").strip()
    env_key_env = os.environ.get("EOS_CHAT_API_KEY_ENV", "").strip()
    if env_provider in PROVIDER_MAP:
        merged["provider"] = env_provider
        spec = PROVIDER_MAP[env_provider]
        if not env_model and not repo_raw.get("model") and not global_raw.get("model"):
            merged["model"] = spec["default_model"]
        if not env_base and not repo_raw.get("base_url") and not global_raw.get("base_url"):
            merged["base_url"] = spec["default_base_url"]
        if not env_key_env and not repo_raw.get("api_key_env") and not global_raw.get("api_key_env"):
            merged["api_key_env"] = spec["default_api_key_env"]
        source = "env"
    if env_model:
        merged["model"] = env_model
        source = "env"
    if env_base:
        merged["base_url"] = env_base
        source = "env"
    if env_key_env:
        merged["api_key_env"] = env_key_env
        source = "env"

    try:
        clean = _sanitize_settings(merged)
    except ValueError as exc:
        sys.stderr.write(f"[eos-chat] Invalid chat settings ({exc}); falling back to defaults.\n")
        clean = dict(DEFAULT_SETTINGS)

    spec = PROVIDER_MAP[clean["provider"]]
    env_var = clean["api_key_env"]
    key_present = bool(os.environ.get(env_var, "").strip()) if env_var else (not spec["requires_key"])

    return {
        **clean,
        "provider_label": spec["label"],
        "provider_kind": spec["kind"],
        "requires_key": spec["requires_key"],
        "api_key_present": key_present,
        "source": source,
        "has_repo_override": bool(repo_raw),
        "global_settings_path": str(global_path),
        "repo_settings_path": str(repo_path),
        "providers": PROVIDER_CATALOG,
    }


def save_settings(repo_root: Path | str, payload: dict[str, Any], *, scope: str = "global") -> dict[str, Any]:
    """Validate and save settings to global ~/.eos/settings.json or per-repo .eos-chat/settings.json."""
    clean = _sanitize_settings(payload)
    target_scope = str(scope or "global").strip().lower()
    if target_scope == "repo":
        with chat_lock(repo_root):
            _write_secure_json(_repo_settings_path(repo_root), clean)
    elif target_scope == "clear_repo":
        with chat_lock(repo_root):
            rp = _repo_settings_path(repo_root)
            if rp.is_file():
                atomic_write_text(rp, "{}\n", encoding="utf-8")
    else:
        _write_secure_json(_global_settings_path(), clean)
    return load_settings(repo_root)


def detect_local_models(base_url: str) -> dict[str, Any]:
    """Query a local OpenAI-compatible server (Ollama / LM Studio / vLLM) on loopback for installed models."""
    url_str = str(base_url or "").strip().rstrip("/")
    parsed = urllib.parse.urlsplit(url_str)
    if parsed.scheme not in ("http", "https") or parsed.hostname not in LOOPBACK_HOSTS:
        raise ValueError("Model auto-detection only allows local loopback URLs (127.0.0.1 / localhost).")
    endpoint = f"{url_str}/models"
    req = urllib.request.Request(endpoint, headers={"Accept": "application/json"}, method="GET")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, json.JSONDecodeError) as exc:
        return {"ok": False, "base_url": url_str, "models": [], "error": f"Could not reach {endpoint}: {exc}"}

    raw_models = data.get("data") if isinstance(data, dict) else None
    if not isinstance(raw_models, list):
        raw_models = data.get("models") if isinstance(data, dict) and isinstance(data.get("models"), list) else []
    models: list[str] = []
    for entry in raw_models:
        if isinstance(entry, dict):
            mid = str(entry.get("id") or entry.get("name") or "").strip()
            if mid and mid not in models:
                models.append(mid)
        elif isinstance(entry, str) and entry.strip() and entry.strip() not in models:
            models.append(entry.strip())
    return {"ok": True, "base_url": url_str, "models": models[:60], "error": ""}


# ---------------------------------------------------------------------------
# Rolling Phased Chat Archive (<repo>/.eos-chat/)
# ---------------------------------------------------------------------------

class ChatArchive:
    """Durable, rolling, searchable phased chat store for one EOS repository."""

    def __init__(self, repo_root: Path | str) -> None:
        self.repo_root = _resolve_chat_repo_root(repo_root)
        self.root = self.repo_root / ".eos-chat"
        self.sessions_dir = self.root / "sessions"
        self.index_path = self.root / "index.json"

    def lock(self) -> contextlib.AbstractContextManager[Path]:
        """Acquire advisory POSIX ``flock`` on ``<chat_dir>/.chat.lock``."""
        return _chat_lock_dir(self.root)

    def _ensure_dirs(self) -> None:
        self.sessions_dir.mkdir(parents=True, exist_ok=True)

    def _phase_jsonl_path(self, phase_id: str) -> Path:
        if not SAFE_PHASE_ID_RE.fullmatch(phase_id):
            raise ValueError(f"Invalid phase_id: {phase_id!r}")
        return self.sessions_dir / f"{phase_id}.jsonl"

    def _phase_summary_path(self, phase_id: str) -> Path:
        if not SAFE_PHASE_ID_RE.fullmatch(phase_id):
            raise ValueError(f"Invalid phase_id: {phase_id!r}")
        return self.sessions_dir / f"{phase_id}.summary.md"

    def _load_index(self) -> dict[str, Any]:
        data = _read_json_file(self.index_path)
        phases = data.get("phases") if isinstance(data.get("phases"), list) else []
        active = str(data.get("active_phase") or "").strip()
        if not phases:
            first = {
                "id": "phase-001",
                "title": "Phase 1",
                "created_at": _utc_now(),
                "sealed_at": None,
                "turn_count": 0,
                "estimated_tokens": 0,
                "summary_preview": "",
            }
            return {"active_phase": "phase-001", "phases": [first]}
        if not active or not any(p.get("id") == active for p in phases):
            active = str(phases[-1].get("id") or "phase-001")
        return {"active_phase": active, "phases": phases}

    def _save_index(self, idx: dict[str, Any]) -> None:
        with self.lock():
            self._ensure_dirs()
            atomic_write_text(self.index_path, json.dumps(idx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def read_phase_messages(self, phase_id: str) -> list[dict[str, Any]]:
        path = self._phase_jsonl_path(phase_id)
        if not path.is_file():
            return []
        out: list[dict[str, Any]] = []
        try:
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    out.append(obj)
        except OSError:
            return []
        return out

    def read_phase_summary(self, phase_id: str) -> str:
        path = self._phase_summary_path(phase_id)
        if not path.is_file():
            return ""
        try:
            return path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            return ""

    def _build_deterministic_summary(self, phase_id: str, messages: list[dict[str, Any]], reason: str = "") -> str:
        """Create a compact, deterministic Markdown handoff capsule when a phase seals."""
        user_msgs = [m for m in messages if m.get("role") == "user"]
        asst_msgs = [m for m in messages if m.get("role") == "assistant"]
        all_text = "\n".join(str(m.get("text") or "") for m in messages)

        # Extract referenced EOS IDs (epics, cards, decisions)
        uids = sorted(set(re.findall(r"\b(?:EPIC_\d+_[A-Z0-9]{2,6}|[A-Z]{1,4}\d?-\d{2,3}|D-\d{8}-\d{2})\b", all_text)))
        proposals_summary: list[str] = []
        for m in asst_msgs:
            for p in (m.get("proposals") or []):
                if isinstance(p, dict):
                    lbl = str(p.get("label") or p.get("action") or "").strip()
                    if lbl and lbl not in proposals_summary:
                        proposals_summary.append(lbl)

        lines = [f"# {phase_id} Handoff Summary", ""]
        if reason:
            lines.append(f"- **Closed reason:** {reason}")
        lines.append(f"- **Sealed at:** {_utc_now()}")
        lines.append(f"- **Messages:** {len(messages)} ({len(user_msgs)} user, {len(asst_msgs)} assistant)")
        if uids:
            lines.append(f"- **Referenced EOS IDs:** {', '.join(uids[:18])}")
        if proposals_summary:
            lines.append(f"- **Proposals drafted:** {'; '.join(proposals_summary[:8])}")
        if user_msgs:
            lines.append("")
            lines.append("## Key User Requests")
            for m in user_msgs[-6:]:
                snippet = " ".join(str(m.get("text") or "").split())[:180]
                lines.append(f"- {snippet}")
        if asst_msgs:
            lines.append("")
            lines.append("## Latest Assistant Outcome")
            last_reply = " ".join(str(asst_msgs[-1].get("text") or "").split())[:260]
            lines.append(f"- {last_reply}")
        return "\n".join(lines).strip() + "\n"

    def append_turn(
        self,
        *,
        user_text: str,
        assistant_text: str,
        provider: str,
        proposals: list[dict[str, Any]] | None = None,
        fallback_reason: str = "",
        budget_tokens: int = 16000,
        rollover_ratio: float = 0.80,
        summarizer: Any = None,
    ) -> dict[str, Any]:
        """Append a user+assistant exchange to the active phase; auto-roll if context budget is reached."""
        with self.lock():
            self._ensure_dirs()
            idx = self._load_index()
            active_id = idx["active_phase"]
            phase_meta = next(p for p in idx["phases"] if p["id"] == active_id)
            now = _utc_now()

            msgs = self.read_phase_messages(active_id)
            next_seq = len(msgs) + 1
            user_rec = {
                "id": f"{active_id}-m{next_seq:03d}",
                "ts": now,
                "role": "user",
                "text": user_text,
            }
            asst_rec = {
                "id": f"{active_id}-m{next_seq + 1:03d}",
                "ts": now,
                "role": "assistant",
                "text": assistant_text,
                "provider": provider,
                "proposals": proposals or [],
                "fallback_reason": fallback_reason,
            }
            msgs.extend([user_rec, asst_rec])

            path = self._phase_jsonl_path(active_id)
            serialized = "\n".join(json.dumps(m, ensure_ascii=False) for m in msgs) + "\n"
            atomic_write_text(path, serialized, encoding="utf-8")

            # Update phase stats
            msg_tokens = sum(estimate_tokens(str(m.get("text") or "")) for m in msgs)
            phase_meta["turn_count"] = len([m for m in msgs if m.get("role") == "user"])
            phase_meta["estimated_tokens"] = msg_tokens
            if phase_meta["turn_count"] == 1:
                short_title = " ".join(user_text.split())[:52]
                if short_title:
                    phase_meta["title"] = short_title
            self._save_index(idx)

            # Check auto-rollover threshold (including baseline snapshot tokens)
            rollover_limit = int(budget_tokens * rollover_ratio)
            effective_tokens = msg_tokens + BASELINE_CONTEXT_TOKENS
            rolled_over = False
            new_phase_id = active_id
            previous_phase_id = None
            handoff_summary = ""

            if effective_tokens >= rollover_limit and phase_meta["turn_count"] >= 3:
                res = self._start_new_phase_unlocked(
                    reason=f"Auto-rolled at ~{effective_tokens:,} / {budget_tokens:,} tokens to prevent context rot",
                    summarizer=summarizer,
                )
                rolled_over = True
                previous_phase_id = res["previous_phase"]
                new_phase_id = res["active_phase"]
                handoff_summary = res["summary"]

            return {
                "phase_id": active_id,
                "active_phase": new_phase_id,
                "rolled_over": rolled_over,
                "previous_phase": previous_phase_id,
                "handoff_summary": handoff_summary,
                "message_tokens": msg_tokens,
                "effective_tokens": effective_tokens,
                "budget_tokens": budget_tokens,
                "rollover_at_tokens": rollover_limit,
            }

    def start_new_phase(self, *, reason: str = "Started fresh phase", summarizer: Any = None) -> dict[str, Any]:
        """Seal the active phase with a compact summary and open phase-(N+1)."""
        with self.lock():
            return self._start_new_phase_unlocked(reason=reason, summarizer=summarizer)

    def _start_new_phase_unlocked(self, *, reason: str = "Started fresh phase", summarizer: Any = None) -> dict[str, Any]:
        """Seal the active phase and open phase-(N+1); caller must hold ``self.lock()``."""
        self._ensure_dirs()
        idx = self._load_index()
        old_id = idx["active_phase"]
        old_meta = next(p for p in idx["phases"] if p["id"] == old_id)
        old_msgs = self.read_phase_messages(old_id)

        # If current phase is completely empty, stay on it cleanly
        if not old_msgs:
            return {
                "previous_phase": old_id,
                "active_phase": old_id,
                "summary": "",
                "created_new": False,
            }

        summary_md = ""
        if callable(summarizer):
            try:
                summary_md = str(summarizer(old_id, old_msgs, reason) or "").strip()
            except Exception:
                summary_md = ""
        if not summary_md:
            summary_md = self._build_deterministic_summary(old_id, old_msgs, reason=reason)
        if not summary_md.endswith("\n"):
            summary_md += "\n"

        atomic_write_text(self._phase_summary_path(old_id), summary_md, encoding="utf-8")
        old_meta["sealed_at"] = _utc_now()
        preview_lines = [ln.strip("- #") for ln in summary_md.splitlines() if ln.strip() and not ln.startswith("#")]
        old_meta["summary_preview"] = " · ".join(preview_lines[:3])[:220]

        next_num = len(idx["phases"]) + 1
        new_id = f"phase-{next_num:03d}"
        while any(p.get("id") == new_id for p in idx["phases"]):
            next_num += 1
            new_id = f"phase-{next_num:03d}"

        new_meta = {
            "id": new_id,
            "title": f"Phase {next_num}",
            "created_at": _utc_now(),
            "sealed_at": None,
            "turn_count": 0,
            "estimated_tokens": 0,
            "summary_preview": "",
        }
        idx["phases"].append(new_meta)
        idx["active_phase"] = new_id
        self._save_index(idx)

        # Seed a lightweight system rollover banner into the new phase
        banner = {
            "id": f"{new_id}-m000",
            "ts": _utc_now(),
            "role": "system",
            "text": (
                f"Started **{new_id}** ({reason}). "
                f"Prior phase **`{old_id}`** ({len(old_msgs)} messages) is archived and searchable; "
                f"its handoff summary stays in rolling memory."
            ),
            "previous_phase": old_id,
        }
        atomic_write_text(
            self._phase_jsonl_path(new_id),
            json.dumps(banner, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return {
            "previous_phase": old_id,
            "active_phase": new_id,
            "summary": summary_md.strip(),
            "created_new": True,
        }

    def recent_sealed_summaries(self, *, max_phases: int = 3, max_chars: int = 2200) -> str:
        """Return compact rolling summaries of the most recent sealed phases."""
        idx = self._load_index()
        sealed = [p for p in idx["phases"] if p.get("sealed_at")]
        if not sealed:
            return ""
        chunks: list[str] = []
        used = 0
        for p in sealed[-max_phases:]:
            txt = self.read_phase_summary(p["id"])
            if not txt:
                continue
            clipped = txt[: max(300, max_chars // max(1, min(len(sealed), max_phases)))]
            if used + len(clipped) > max_chars:
                break
            chunks.append(clipped)
            used += len(clipped)
        return "\n\n---\n\n".join(chunks)

    def search_history(
        self,
        query: str,
        *,
        limit: int = 12,
        exclude_phase: str | None = None,
    ) -> list[dict[str, Any]]:
        """Full-text keyword search across all saved chat phases and summaries."""
        clean_q = str(query or "").strip().lower()
        tokens = [t for t in re.findall(r"[a-z0-9_-]{2,}", clean_q) if t not in _STOPWORDS]
        if not tokens:
            return []

        idx = self._load_index()
        hits: list[tuple[float, dict[str, Any]]] = []
        total_phases = max(1, len(idx["phases"]))

        for p_idx, p in enumerate(idx["phases"]):
            pid = p["id"]
            if exclude_phase and pid == exclude_phase:
                continue
            recency_boost = 0.05 * (p_idx / total_phases)
            for msg in self.read_phase_messages(pid):
                if msg.get("role") == "system":
                    continue
                txt = str(msg.get("text") or "")
                low = txt.lower()
                matched = sum(1 for tok in tokens if tok in low)
                if matched <= 0:
                    continue
                exact_bonus = 1.5 if clean_q in low else 0.0
                score = matched + exact_bonus + recency_boost
                excerpt = " ".join(txt.split())[:260]
                hits.append((
                    score,
                    {
                        "phase_id": pid,
                        "phase_title": p.get("title") or pid,
                        "message_id": msg.get("id") or "",
                        "role": msg.get("role") or "user",
                        "ts": msg.get("ts") or "",
                        "score": round(score, 2),
                        "excerpt": excerpt,
                    },
                ))
        hits.sort(key=lambda pair: (pair[0], pair[1].get("ts") or ""), reverse=True)
        return [item for _score, item in hits[: max(1, min(limit, 30))]]

    def get_state(
        self,
        *,
        phase_id: str | None = None,
        budget_tokens: int = 16000,
        rollover_ratio: float = 0.80,
    ) -> dict[str, Any]:
        """Return active (or requested) phase messages, token meter, and full phase catalog."""
        idx = self._load_index()
        active_id = idx["active_phase"]
        selected_id = active_id
        if phase_id and SAFE_PHASE_ID_RE.fullmatch(phase_id):
            if any(p.get("id") == phase_id for p in idx["phases"]):
                selected_id = phase_id

        messages = self.read_phase_messages(selected_id)
        active_msgs = messages if selected_id == active_id else self.read_phase_messages(active_id)
        msg_tokens = sum(estimate_tokens(str(m.get("text") or "")) for m in active_msgs if m.get("role") != "system")
        effective_tokens = msg_tokens + (BASELINE_CONTEXT_TOKENS if active_msgs else 0)
        rollover_at = int(budget_tokens * rollover_ratio)
        pct = min(100, int(round((effective_tokens / max(1, budget_tokens)) * 100)))

        return {
            "active_phase": active_id,
            "selected_phase": selected_id,
            "is_viewing_archive": selected_id != active_id,
            "messages": messages,
            "selected_summary": self.read_phase_summary(selected_id),
            "phases": idx["phases"],
            "token_meter": {
                "message_tokens": msg_tokens,
                "effective_tokens": effective_tokens,
                "budget_tokens": budget_tokens,
                "rollover_at_tokens": rollover_at,
                "percent": pct,
            },
            "archive_dir": ".eos-chat",
        }
