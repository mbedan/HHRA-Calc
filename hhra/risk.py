"""Risk and hazard from EPCs and RBCs, with totals, contributions and organ HIs.

Mirrors the T3 and Risk Summary tabs of Prelim_RiskCalcs.xlsx:
    ELCR = EPC / RBC_cancer x TR
    HQ   = EPC / RBC_noncancer x THQ
Totals are sums down the COPC column; percent contribution is each chemical's share.
"""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass, field

from .rbc import CANCER, NONCANCER, Targets

#: Cumulative risks and hazard indices print to this many significant figures.
CUMULATIVE_SIG_FIGS = 1
#: Chemical-specific risks and hazard quotients print to this many significant figures.
CHEMICAL_SIG_FIGS = 2
#: Contribution below this fraction prints as "<0.1%" rather than a number.
CONTRIBUTION_FLOOR = 0.001
#: A chemical is a primary contributor at or above these, where the total exceeds them.
PRIMARY_RISK = 1e-06
PRIMARY_HQ = 1.0


@dataclass
class ChemicalResult:
    cas_rn: str
    analyte: str
    epc: float
    epc_units: str
    epc_basis: str = ""
    rbc_cancer: float | None = None
    rbc_noncancer: float | None = None
    risk: float | None = None
    hq: float | None = None
    risk_contribution: float | None = None
    hq_contribution: float | None = None
    target_organs: tuple[str, ...] = ()
    primary_contributor: bool = False


@dataclass
class ScenarioResult:
    """One receptor and exposure medium: the column block of a T3 tab."""

    receptor: str
    medium: str
    chemicals: list[ChemicalResult] = field(default_factory=list)
    total_risk: float = 0.0
    hazard_index: float = 0.0
    organ_hazard_index: dict[str, float] = field(default_factory=dict)

    @property
    def primary_contributors(self) -> list[ChemicalResult]:
        return [c for c in self.chemicals if c.primary_contributor]


def chemical_risk(epc: float, rbc_cancer: float | None, targets: Targets = Targets()) -> float | None:
    """ELCR = EPC / RBC_cancer x TR. None when the chemical has no cancer RBC."""
    if rbc_cancer is None:
        return None
    return epc / rbc_cancer * targets.tr


def chemical_hq(epc: float, rbc_noncancer: float | None, targets: Targets = Targets()) -> float | None:
    """HQ = EPC / RBC_noncancer x THQ. None when the chemical has no noncancer RBC."""
    if rbc_noncancer is None:
        return None
    return epc / rbc_noncancer * targets.thq


def summarize(receptor: str, medium: str, chemicals: list[ChemicalResult],
              targets: Targets = Targets()) -> ScenarioResult:
    """Fill in risk, hazard, totals, contributions and organ HIs for one scenario."""
    result = ScenarioResult(receptor=receptor, medium=medium, chemicals=chemicals)
    for chem in chemicals:
        chem.risk = chemical_risk(chem.epc, chem.rbc_cancer, targets)
        chem.hq = chemical_hq(chem.epc, chem.rbc_noncancer, targets)
    result.total_risk = sum(c.risk for c in chemicals if c.risk is not None)
    result.hazard_index = sum(c.hq for c in chemicals if c.hq is not None)
    organs: dict[str, float] = defaultdict(float)
    for chem in chemicals:
        chem.risk_contribution = (
            None if chem.risk is None or not result.total_risk else chem.risk / result.total_risk)
        chem.hq_contribution = (
            None if chem.hq is None or not result.hazard_index else chem.hq / result.hazard_index)
        chem.primary_contributor = is_primary(chem, result)
        if chem.hq:
            for organ in chem.target_organs:
                organs[organ] += chem.hq
    result.organ_hazard_index = dict(sorted(organs.items()))
    return result


def is_primary(chem: ChemicalResult, scenario: ScenarioResult) -> bool:
    """Primary contributor, as defined in the Prelim_RiskCalcs footnote.

    A chemical whose own risk is at or above 1E-06, or whose own HQ is at or above 1,
    but only where the cumulative risk exceeds 1E-06 or the cumulative HI exceeds 1.
    """
    if scenario.total_risk > PRIMARY_RISK and chem.risk is not None and chem.risk >= PRIMARY_RISK:
        return True
    if scenario.hazard_index > PRIMARY_HQ and chem.hq is not None and chem.hq >= PRIMARY_HQ:
        return True
    return False


def format_contribution(value: float | None) -> str:
    """Percent contribution as the tables print it: '--', '<0.1%' or a percentage."""
    if value is None:
        return "--"
    if value < CONTRIBUTION_FLOOR:
        return "<0.1%"
    return f"{value * 100:.1f}%"


def round_to_significant(value: float, digits: int = CUMULATIVE_SIG_FIGS) -> float:
    """Round to a number of significant figures."""
    if not value:
        return 0.0
    factor = 10 ** (digits - 1 - math.floor(math.log10(abs(value))))
    return round(value * factor) / factor


def format_cumulative_risk(value: float | None, digits: int = CUMULATIVE_SIG_FIGS) -> str:
    """Cumulative cancer risk as the summary tables print it: one significant figure, 9E-05.

    Cumulative risks and hazard indices by medium and by receptor carry one significant
    figure, chemical rows two (Mike, 2026-12-21 and 2026-12-23). Rounding belongs to the
    report writers, and only to the summary tables: the stored values stay full precision,
    the data and EPC tables print what they hold, and totals still add up to their rows.
    """
    if value is None:
        return "--"
    if value == 0:
        return "0"
    return f"{round_to_significant(value, digits):.{digits - 1}E}"


def format_hazard_index(value: float | None, digits: int = CUMULATIVE_SIG_FIGS) -> str:
    """Cumulative hazard index as the summary tables print it: one figure, so 3.79 is 4."""
    if value is None:
        return "--"
    if value == 0:
        return "0"
    rounded = round_to_significant(value, digits)
    exponent = math.floor(math.log10(abs(rounded)))
    if exponent < -2:
        # A small hazard quotient reads better in scientific notation, as the tables show it.
        return f"{rounded:.{digits - 1}E}"
    if exponent >= digits - 1:
        return f"{rounded:.0f}"
    return f"{rounded:.{digits - 1 - exponent}f}"


def format_chemical_risk(value: float | None, digits: int = CHEMICAL_SIG_FIGS) -> str:
    """A chemical's own cancer risk in a summary table: two significant figures, 2.5E-05."""
    return format_cumulative_risk(value, digits)


def format_chemical_hq(value: float | None, digits: int = CHEMICAL_SIG_FIGS) -> str:
    """A chemical's own hazard quotient in a summary table: two significant figures."""
    return format_hazard_index(value, digits)


def cumulative(scenarios: list[ScenarioResult], combinations: dict[str, list[str]],
               receptor: str | None = None) -> dict[str, dict[str, float]]:
    """Sum named combinations of exposure media for a receptor.

    ``combinations`` maps a label to the media it sums, for example
    ``{"Surface soil and groundwater": ["Surface Soil", "Groundwater"]}``. The set is a
    run config value: a standard set ships with the engine and a run can redefine it,
    because the combinations vary with project and site requirements (Mike, 2026-12-21).
    """
    out: dict[str, dict[str, float]] = {}
    for label, media in combinations.items():
        rows = [s for s in scenarios if s.medium in media
                and (receptor is None or s.receptor == receptor)]
        if not rows:
            continue
        total_risk = sum(s.total_risk for s in rows)
        hazard_index = sum(s.hazard_index for s in rows)
        out[label] = {
            "total_risk": total_risk,
            "hazard_index": hazard_index,
            "total_risk_text": format_cumulative_risk(total_risk),
            "hazard_index_text": format_hazard_index(hazard_index),
            "media": [s.medium for s in rows],
        }
    return out


def organ_hazard_table(scenario: ScenarioResult, floor: float = PRIMARY_HQ) -> list[dict]:
    """Target-organ HI rows for one scenario, printed only where the total HI exceeds 1.

    Version 1 prints this as its own table rather than extra columns (Mike, 2026-12-21),
    because a chemical can act on more than one organ and the organ list varies by run.
    """
    if scenario.hazard_index <= floor:
        return []
    rows = []
    for organ, hi in scenario.organ_hazard_index.items():
        contributors = [c.analyte for c in scenario.chemicals
                        if organ in c.target_organs and c.hq]
        rows.append({"target_organ": organ, "hazard_index": hi, "copcs": contributors})
    return sorted(rows, key=lambda r: r["hazard_index"], reverse=True)
