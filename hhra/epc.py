"""EPC selection (spec: 'EPC selection and ProUCL integration'; rule R6.10)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass
class EPC:
    value: float
    basis: str


def select_epc(suggested_ucls: Iterable[float], max_detect: float, n_results: int, n_detects: int,
               min_results: int = 10, min_detects: int = 4, override: float | None = None,
               override_reason: str | None = None) -> EPC:
    """Pick the EPC: the maximum suggested UCL, capped at the maximum detect (v1 rule).

    A UCL is only used with at least ``min_detects`` detections and ``min_results``
    results. The defaults follow the ProUCL 5.2 user's guide (USEPA 2022); both are run
    config values, because site-specific requirements change them (Mike, 2026-12-21).
    """
    if override is not None:
        if not override_reason:
            raise ValueError("An EPC override needs a stated reason")
        return EPC(float(override), f"User override: {override_reason}")
    if n_results < min_results or n_detects < min_detects:
        return EPC(float(max_detect), "Max detect (insufficient data)")
    ucls = [float(u) for u in suggested_ucls if u is not None]
    if not ucls:
        return EPC(float(max_detect), "Max detect (no UCL reported)")
    ucl = max(ucls)
    if ucl > max_detect:
        return EPC(float(max_detect), "Max detect (UCL > max)")
    return EPC(ucl, "95% UCL (max of ProUCL suggestions)")
