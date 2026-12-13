"""Bench B (`--bench orchestration`) modular suite registry (Suites 6-7)."""

from __future__ import annotations

from .s6_panels_personas import SUITE_SPEC as S6_SPEC
from .s7_workflows_teams import SUITE_SPEC as S7_SPEC

ORCHESTRATION_SUITES = (
    S6_SPEC,
    S7_SPEC,
)

__all__ = ["ORCHESTRATION_SUITES"]
