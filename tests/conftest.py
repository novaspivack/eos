"""Pytest session isolation for EOS tests.

Prevents the developer's live host ``~/.eos/master_policy.yaml`` or global
registry from leaking into isolated test repositories unless a test explicitly
configures ``CNS_GLOBAL_HOME`` or ``CNS_MASTER_POLICY_PATH``.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Iterator

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _isolate_eos_global_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    isolated_home = tmp_path / ".cns_test_global_home"
    isolated_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("CNS_GLOBAL_HOME", str(isolated_home))
    monkeypatch.delenv("EOS_GLOBAL_HOME", raising=False)
    monkeypatch.delenv("CNS_MASTER_POLICY_PATH", raising=False)
    # Prevent temporary installed-repo copies (`tmp_path/.../cns`) from staying
    # prepended to sys.path across tests under pytest-xdist `--dist worksteal`.
    orig_sys_path = list(sys.path)
    try:
        yield
    finally:
        tmp_prefix = str(tmp_path.resolve())
        cleaned = [p for p in sys.path if not str(p).startswith(tmp_prefix)]
        # Preserve any newly added repo-local paths while restoring original order
        for p in orig_sys_path:
            if p not in cleaned:
                cleaned.append(p)
        sys.path[:] = cleaned
        # Ensure live repo framework/ never gets shadowed by stale entries
        fw = str(_REPO_ROOT / "framework")
        if fw in sys.path and sys.path[0] != fw:
            sys.path.remove(fw)
            sys.path.insert(0, fw)
