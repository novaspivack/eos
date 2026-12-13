"""Bench A (`--bench autopilot`) modular suite registry (Suites 1-5)."""

from __future__ import annotations

from .s1_engineering_selfheal import SUITE_SPEC as S1_SPEC
from .s2_research_breakthrough import SUITE_SPEC as S2_SPEC
from .s3_autonomy_dials import SUITE_SPEC as S3_SPEC
from .s4_breakers_chaos import SUITE_SPEC as S4_SPEC
from .s5_multi_user_coord import SUITE_SPEC as S5_SPEC

AUTOPILOT_SUITES = (
    S1_SPEC,
    S2_SPEC,
    S3_SPEC,
    S4_SPEC,
    S5_SPEC,
)

__all__ = ["AUTOPILOT_SUITES"]
