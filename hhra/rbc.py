"""Risk-based concentrations: the RSL equations solved for concentration.

Mirrors the RBC tabs of Prelim_RiskCalcs.xlsx, which is the form Mike's tables use:
an RBC per chemical, receptor, medium, route and endpoint, with routes combined as
reciprocals. Risk then follows from EPC / RBC in :mod:`hhra.risk`.

Equations follow the current USEPA RSL User's Guide; the water dermal route follows
RAGS Part E.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from .libraries import ExposureFactors, ToxValue

CANCER = "cancer"
NONCANCER = "noncancer"


@dataclass(frozen=True)
class Targets:
    """Target risk and hazard for a run. THQ is asked for at each run (0.1 or 1)."""

    tr: float = 1e-06
    thq: float = 1.0

    def for_endpoint(self, endpoint: str) -> float:
        return self.tr if endpoint == CANCER else self.thq


@dataclass(frozen=True)
class RBC:
    """One risk-based concentration, with enough context for a report table."""

    cas_rn: str
    receptor: str
    medium: str
    route: str
    endpoint: str
    value: float | None
    units: str
    basis: str = ""

    def __bool__(self) -> bool:
        return self.value is not None


def _rbc(factors: ExposureFactors, tox: ToxValue, endpoint: str, value: float | None,
         units: str, basis: str) -> RBC:
    return RBC(tox.cas_rn, factors.receptor, factors.medium, factors.route, endpoint,
               value, units, basis)


def ingestion_rbc(tox: ToxValue, factors: ExposureFactors, endpoint: str,
                  targets: Targets = Targets()) -> RBC:
    """Incidental ingestion of soil or sediment, or ingestion of water.

    Cancer, single-age receptor:
        RBC = TR x AT_c x BW / (CSF x CF x RBA x EF x ED x IR x FI)
    Cancer, resident (age-adjusted intake factor replaces BW, EF, ED and IR):
        RBC = TR x AT_c / (CSF x CF x RBA x IF_res_adj)
    Noncancer:
        RBC = THQ x AT_n x BW x RfD / (RBA x CF x EF x ED x IR x FI)
    """
    units = _units(factors.medium)
    if endpoint == CANCER:
        if tox.csf is None:
            return _rbc(factors, tox, endpoint, None, units, "No oral CSF")
        if factors.age_adjusted_intake is not None:
            value = (targets.tr * factors.at_c) / (
                tox.csf * factors.cf * factors.rba * factors.age_adjusted_intake)
            return _rbc(factors, tox, endpoint, value, units, "Age-adjusted intake factor")
        value = (targets.tr * factors.at_c * factors.bw) / (
            tox.csf * factors.cf * factors.rba * factors.ef * factors.ed * factors.ir * factors.fi)
        return _rbc(factors, tox, endpoint, value, units, "Oral CSF")
    if tox.rfd is None:
        return _rbc(factors, tox, endpoint, None, units, "No RfD")
    value = (targets.thq * factors.at_n * factors.bw * tox.rfd) / (
        factors.rba * factors.cf * factors.ef * factors.ed * factors.ir * factors.fi)
    return _rbc(factors, tox, endpoint, value, units, "Oral RfD")


def dermal_soil_rbc(tox: ToxValue, factors: ExposureFactors, endpoint: str,
                    targets: Targets = Targets()) -> RBC:
    """Dermal contact with soil or sediment.

    Cancer: RBC = TR x AT_c x BW / (CSF_derm x CF x EF x ED x SA x AF x ABS_d)
    Noncancer: RBC = THQ x AT_n x BW x RfD_derm / (CF x EF x ED x SA x AF x ABS_d)
    The resident form replaces BW, EF, ED, SA and AF with DF_res_adj.
    """
    units = _units(factors.medium)
    if tox.abs_d is None:
        return _rbc(factors, tox, endpoint, None, units, "No dermal absorption factor")
    if endpoint == CANCER:
        if tox.csf_dermal is None:
            return _rbc(factors, tox, endpoint, None, units, "No oral CSF")
        if factors.age_adjusted_dermal is not None:
            value = (targets.tr * factors.at_c) / (
                tox.csf_dermal * factors.cf * factors.age_adjusted_dermal * tox.abs_d)
            return _rbc(factors, tox, endpoint, value, units, "Age-adjusted dermal factor")
        value = (targets.tr * factors.at_c * factors.bw) / (
            tox.csf_dermal * factors.cf * factors.ef * factors.ed * factors.sa
            * factors.af * tox.abs_d)
        return _rbc(factors, tox, endpoint, value, units, "Dermal CSF")
    if tox.rfd_dermal is None:
        return _rbc(factors, tox, endpoint, None, units, "No RfD")
    # Noncancer takes no age adjustment: the resident child is the driving age group,
    # so the child's BW, EF, ED, SA, AF and AT-N are used as they stand.
    value = (targets.thq * factors.at_n * factors.bw * tox.rfd_dermal) / (
        factors.cf * factors.ef * factors.ed * factors.sa * factors.af * tox.abs_d)
    return _rbc(factors, tox, endpoint, value, units, "Dermal RfD")


def dermal_water_rbc(tox: ToxValue, factors: ExposureFactors, endpoint: str,
                     targets: Targets = Targets()) -> RBC:
    """Dermal contact with water (RAGS Part E).

    The allowable absorbed dose per event follows from the target:
        DA_event = target x tox value x BW x AT / (EV x EF x ED x SA x CF)
    and the concentration follows from DA_event through the Kp term, which branches
    on whether the event time has reached steady state (t_event <= t*).
    """
    units = _units(factors.medium)
    criterion = tox.csf_dermal if endpoint == CANCER else tox.rfd_dermal
    if criterion is None:
        return _rbc(factors, tox, endpoint, None, units,
                    "No oral CSF" if endpoint == CANCER else "No RfD")
    if None in (tox.kp, tox.fa, tox.tau, tox.b, tox.t_star) or factors.t_event is None:
        return _rbc(factors, tox, endpoint, None, units, "No dermal permeability data")
    at = factors.at_c if endpoint == CANCER else factors.at_n
    target = targets.for_endpoint(endpoint)
    dose = target / criterion if endpoint == CANCER else target * criterion
    da_event = (dose * factors.bw * at) / (
        factors.ev * factors.ef * factors.ed * factors.sa * factors.cf)
    value = da_event / (factors.cf2 * _kp_term(tox, factors.t_event))
    basis = "RAGS E, t_event <= t*" if factors.t_event <= tox.t_star else "RAGS E, t_event > t*"
    return _rbc(factors, tox, endpoint, value, units, basis)


def _kp_term(tox: ToxValue, t_event: float) -> float:
    """The cm/event term of the RAGS Part E dermal water equations."""
    if t_event <= tox.t_star:
        return 2 * tox.fa * tox.kp * math.sqrt((6 * tox.tau * t_event) / math.pi)
    return tox.fa * tox.kp * (
        (t_event / (1 + tox.b))
        + 2 * tox.tau * ((1 + 3 * tox.b + 3 * tox.b ** 2) / (1 + tox.b) ** 2))


def combine(*rbcs: RBC) -> float | None:
    """Combine route-specific RBCs as reciprocals, the way the RSL calculator does.

    A route with no criterion contributes nothing. Returns None when no route has one.
    """
    total = 0.0
    for rbc in rbcs:
        if rbc is None:
            continue
        value = rbc.value if isinstance(rbc, RBC) else rbc
        if value:
            total += 1.0 / value
    return None if total == 0 else 1.0 / total


def _units(medium: str) -> str:
    return "ug/L" if medium.lower() in {"groundwater", "surface water", "water"} else "mg/kg"
