"""Pytest session isolation for EOS tests.

Prevents the developer's live host ``~/.eos/master_policy.yaml`` or global
registry from leaking into isolated test repositories unless a test explicitly
configures ``EOS_GLOBAL_HOME`` or ``EOS_MASTER_POLICY_PATH``.
"""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolate_eos_global_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    isolated_home = tmp_path / ".eos_test_global_home"
    isolated_home.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("EOS_GLOBAL_HOME", str(isolated_home))
    monkeypatch.delenv("EOS_MASTER_POLICY_PATH", raising=False)
