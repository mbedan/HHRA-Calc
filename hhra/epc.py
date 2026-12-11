"""EPC selection (spec: 'EPC selection and ProUCL integration'; rule R6.10)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass
class EPC:
    value: float
    basis: str


def select_epc(suggested_ucls: Iterable[float], max_detect: float, n_results: int, n_detects: int,
               min_results: int = 8, min_detects: int = 5, override: float | None = None,
               override_reason: str | None = None) -> EPC:
    """Pick the EPC: the maximum suggested UCL, capped at the maximum detect (v1 rule)."""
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
