"""Deterministic <= 5s process-group watchdog for opt-in ``modules/autopilot/``.

Pure Python 3.9+ stdlib. Monitors spawned runner ``pid``/``pgid`` against
wall-clock timeouts and ``poll_halt_fn()`` (kill-switch, ``board_paused``,
or Red budget), enforcing ``SIGTERM -> grace_seconds -> SIGKILL`` over the
entire process group via ``os.killpg(pgid, ...)`` and reaping cleanly.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

for _cand in (_HERE.parent.parent, _HERE.parent.parent / "framework"):
    if (_cand / "eos_autopilot_kernel.py").is_file():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break

import eos_autopilot_kernel  # noqa: E402

try:
    from . import runners  # noqa: E402
except ImportError:
    import runners  # type: ignore[no-redef]


DEFAULT_GRACE_SECONDS = 5.0
MIN_GRACE_SECONDS = 0.05
DEFAULT_POLL_INTERVAL = 0.025
DEFAULT_MAX_TAIL_BYTES = 8192


def _drain_stream(stream: Any, chunks: list[bytes], max_keep_bytes: int) -> None:
    if stream is None:
        return
    total = 0
    try:
        while True:
            chunk = stream.read(4096)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            while total > max_keep_bytes and len(chunks) > 1:
                dropped = chunks.pop(0)
                total -= len(dropped)
    except (OSError, ValueError):
        pass
    finally:
        try:
            stream.close()
        except OSError:
            pass


def _decode_tail(chunks: list[bytes], max_tail_bytes: int) -> str:
    if not chunks:
        return ""
    raw = b"".join(chunks)
    if len(raw) > max_tail_bytes:
        raw = raw[-max_tail_bytes:]
    text = raw.decode("utf-8", errors="replace")
    return eos_autopilot_kernel.scrub_secrets(text)


def _normalize_halt_signal(raw: Any) -> str:
    if raw is None or raw is False:
        return ""
    if raw is True:
        return "halt_requested"
    if isinstance(raw, tuple) and len(raw) >= 1:
        if not raw[0]:
            return ""
        reason = str(raw[1] if len(raw) > 1 else "").strip()
        return reason or "halt_requested"
    text = str(raw).strip()
    return text


def _signal_process_group(pgid: int, sig: int, proc: subprocess.Popen[bytes]) -> None:
    self_pgid = os.getpgrp() if hasattr(os, "getpgrp") else -1
    if hasattr(os, "killpg") and pgid > 1 and pgid != self_pgid:
        try:
            os.killpg(pgid, sig)
            return
        except ProcessLookupError:
            return
        except PermissionError:
            pass
        except OSError:
            pass
    try:
        if sig == signal.SIGKILL:
            proc.kill()
        else:
            proc.terminate()
    except ProcessLookupError:
        pass
    except OSError:
        pass


def run_with_watchdog(
    argv: Sequence[str],
    *,
    cwd: Path | str,
    env: Mapping[str, str] | None = None,
    timeout_seconds: float = 300.0,
    grace_seconds: float = DEFAULT_GRACE_SECONDS,
    poll_halt_fn: Callable[[], Any] | None = None,
    poll_interval: float = DEFAULT_POLL_INTERVAL,
    stdin_text: str | None = None,
    max_tail_bytes: int = DEFAULT_MAX_TAIL_BYTES,
    repo_root: Path | str | None = None,
    on_spawn: Callable[[int, int], Any] | None = None,
    prompt_arg_indices: Sequence[int] = (),
) -> dict[str, Any]:
    """Run ``argv`` in a dedicated session/pgid under deterministic watchdog supervision.

    Monitors child ``pid``/``pgid`` until exit, ``timeout_seconds``, or
    ``poll_halt_fn()`` returning a truthy halt reason. On halt or timeout:
    sends ``SIGTERM`` via ``os.killpg(pgid, signal.SIGTERM)``, waits up to
    ``grace_seconds`` (default ``5.0s``), escalates surviving processes to
    ``SIGKILL`` via ``os.killpg(pgid, signal.SIGKILL)``, reaps cleanly, and
    returns a structured receipt.
    """
    clean_argv = runners.validate_runner_argv(argv, prompt_arg_indices=prompt_arg_indices)
    eff_timeout = float(timeout_seconds)
    if eff_timeout <= 0.0:
        raise ValueError("timeout_seconds must be > 0")
    eff_grace = max(MIN_GRACE_SECONDS, float(grace_seconds))
    eff_poll = max(0.005, min(float(poll_interval), 0.25))
    eff_tail = max(256, int(max_tail_bytes))

    work_dir = Path(cwd).expanduser().resolve()
    if not work_dir.is_dir():
        raise ValueError(f"Watchdog cwd does not exist: {work_dir}")

    safe_env = (
        runners.scrub_forbidden_env(env)
        if env is not None
        else runners.build_runner_env(repo_root=repo_root, worktree_path=work_dir)
    )

    t0 = time.monotonic()
    proc = runners.launch_runner(
        clean_argv,
        cwd=work_dir,
        env=safe_env,
        stdin_pipe=(stdin_text is not None),
        repo_root=repo_root,
        prompt_arg_indices=prompt_arg_indices,
    )

    pid = int(proc.pid)
    try:
        pgid = int(os.getpgid(pid)) if hasattr(os, "getpgid") else pid
    except OSError:
        pgid = pid

    if on_spawn is not None:
        try:
            on_spawn(pid, pgid)
        except Exception:  # noqa: BLE001
            pass

    stdout_chunks: list[bytes] = []
    stderr_chunks: list[bytes] = []
    out_thread = threading.Thread(
        target=_drain_stream,
        args=(proc.stdout, stdout_chunks, eff_tail * 4),
        daemon=True,
    )
    err_thread = threading.Thread(
        target=_drain_stream,
        args=(proc.stderr, stderr_chunks, eff_tail * 4),
        daemon=True,
    )
    out_thread.start()
    err_thread.start()

    if stdin_text is not None and proc.stdin is not None:
        try:
            proc.stdin.write(stdin_text.encode("utf-8"))
            proc.stdin.flush()
        except OSError:
            pass
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass

    deadline = t0 + eff_timeout
    halted = False
    halt_reason = ""
    escalated_sigkill = False

    while True:
        rc = proc.poll()
        if rc is not None:
            break

        if poll_halt_fn is not None:
            try:
                raw_halt = poll_halt_fn()
            except Exception as exc:  # noqa: BLE001 — fail-closed on halt probe failure
                raw_halt = f"poll_halt_error:{exc}"
            reason = _normalize_halt_signal(raw_halt)
            if reason:
                halted = True
                halt_reason = reason
                break

        now = time.monotonic()
        if now >= deadline:
            halted = True
            halt_reason = "timeout"
            break

        sleep_for = min(eff_poll, max(0.005, deadline - now))
        time.sleep(sleep_for)

    if halted:
        _signal_process_group(pgid, signal.SIGTERM, proc)
        grace_deadline = time.monotonic() + eff_grace
        while proc.poll() is None and time.monotonic() < grace_deadline:
            time.sleep(min(0.02, max(0.005, grace_deadline - time.monotonic())))

        if proc.poll() is None:
            escalated_sigkill = True
            _signal_process_group(pgid, signal.SIGKILL, proc)
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                pass
    else:
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            pass

    exit_code = proc.returncode if proc.returncode is not None else -signal.SIGKILL
    out_thread.join(timeout=1.0)
    err_thread.join(timeout=1.0)
    elapsed_ms = max(0, int(round((time.monotonic() - t0) * 1000.0)))

    return {
        "exit_code": int(exit_code),
        "halted": bool(halted),
        "halt_reason": halt_reason,
        "escalated_sigkill": bool(escalated_sigkill),
        "elapsed_ms": elapsed_ms,
        "pid": pid,
        "pgid": pgid,
        "stdout_tail": _decode_tail(stdout_chunks, eff_tail),
        "stderr_tail": _decode_tail(stderr_chunks, eff_tail),
    }


__all__ = [
    "DEFAULT_GRACE_SECONDS",
    "DEFAULT_MAX_TAIL_BYTES",
    "DEFAULT_POLL_INTERVAL",
    "MIN_GRACE_SECONDS",
    "run_with_watchdog",
]
