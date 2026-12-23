"""The engine must run for non-PFAS chemicals as well as PFAS (Mike, 2026-12-23).

Nothing in the engine is PFAS-specific: a chemical is whatever its CAS number looks up.
These tests use benzo(a)pyrene, arsenic and trichloroethene, and check the RBC-based
result against an independent forward intake calculation, the way RAGS Part D tables
derive risk. The two agree for any chemical, which is what makes the inversion safe.
"""
import pytest

from hhra.libraries import ExposureLibrary, ToxicityLibrary
from hhra.rbc import CANCER, NONCANCER, Targets, combine, dermal_soil_rbc, ingestion_rbc
from hhra.risk import ChemicalResult, summarize

TARGETS = Targets(tr=1e-06, thq=1.0)

TOX = ToxicityLibrary.from_records([
    # Oral values of the kind the RSL tables carry for these chemicals.
    dict(cas_rn="50-32-8", analyte="Benzo(a)pyrene", rfd=0.0003, csf=1.0, giabs=1,
         abs_d=0.13, target_organs="Developmental"),
    dict(cas_rn="7440-38-2", analyte="Arsenic", rfd=0.0003, csf=1.5, giabs=0.03,
         abs_d=0.03, target_organs="Skin; Cardiovascular"),
    dict(cas_rn="79-01-6", analyte="Trichloroethene", rfd=0.0005, csf=0.046, giabs=1,
         abs_d=None, target_organs="Immune; Developmental"),
])

EXPOSURE = ExposureLibrary.from_records([
    dict(receptor="Industrial Worker", medium="Soil", route="ingestion", ir=100, ef=250, ed=25,
         bw=80, at_n=9125, at_c=25550, cf=1e-06),
    dict(receptor="Industrial Worker", medium="Soil", route="dermal", sa=6032, af=0.12, ef=250,
         ed=25, bw=80, at_n=9125, at_c=25550, cf=1e-06),
])

SOIL_EPC = {"50-32-8": 0.42, "7440-38-2": 8.4, "79-01-6": 0.031}


def forward_risk(cas: str, epc: float, endpoint: str) -> float:
    """Risk or hazard the RAGS Part D way: intake per route, then intake x toxicity value."""
    tox = TOX.get(cas)
    ing = EXPOSURE.get("Industrial Worker", "Soil", "ingestion")
    der = EXPOSURE.get("Industrial Worker", "Soil", "dermal")
    at = ing.at_c if endpoint == CANCER else ing.at_n
    cdi_ing = (epc * ing.ir * ing.fi * ing.ef * ing.ed * ing.cf * ing.rba) / (ing.bw * at)
    cdi_derm = 0.0
    if tox.abs_d is not None:
        cdi_derm = (epc * der.sa * der.af * tox.abs_d * der.cf * der.ef * der.ed) / (der.bw * at)
    if endpoint == CANCER:
        return cdi_ing * tox.csf + cdi_derm * tox.csf_dermal
    return cdi_ing / tox.rfd + cdi_derm / tox.rfd_dermal


def engine_rbcs(cas: str, endpoint: str) -> float | None:
    tox = TOX.get(cas)
    return combine(
        ingestion_rbc(tox, EXPOSURE.get("Industrial Worker", "Soil", "ingestion"), endpoint,
                      TARGETS),
        dermal_soil_rbc(tox, EXPOSURE.get("Industrial Worker", "Soil", "dermal"), endpoint,
                        TARGETS))


@pytest.mark.parametrize("cas", list(SOIL_EPC))
@pytest.mark.parametrize("endpoint", [CANCER, NONCANCER])
def test_rbc_result_matches_a_forward_intake_calculation(cas, endpoint):
    epc = SOIL_EPC[cas]
    rbc = engine_rbcs(cas, endpoint)
    target = TARGETS.for_endpoint(endpoint)
    assert rbc is not None
    assert epc / rbc * target == pytest.approx(forward_risk(cas, epc, endpoint), rel=1e-12)


def test_a_chemical_with_no_dermal_absorption_factor_still_runs():
    """Trichloroethene has no soil ABS_d, so only the ingestion route contributes."""
    tox = TOX.get("79-01-6")
    ing = ingestion_rbc(tox, EXPOSURE.get("Industrial Worker", "Soil", "ingestion"), CANCER,
                        TARGETS)
    der = dermal_soil_rbc(tox, EXPOSURE.get("Industrial Worker", "Soil", "dermal"), CANCER,
                          TARGETS)
    assert der.value is None and combine(ing, der) == pytest.approx(ing.value)


def test_giabs_below_one_adjusts_the_dermal_criterion_once():
    """Arsenic's GIABS is 0.03, so the dermal values differ from the oral ones."""
    arsenic = TOX.get("7440-38-2")
    assert arsenic.rfd_dermal == pytest.approx(0.0003 * 0.03)
    assert arsenic.csf_dermal == pytest.approx(1.5 / 0.03)


def test_a_mixed_non_pfas_scenario_totals_and_organ_his():
    chemicals = []
    for cas, epc in SOIL_EPC.items():
        chemicals.append(ChemicalResult(
            cas_rn=cas, analyte=TOX.get(cas).analyte, epc=epc, epc_units="mg/kg",
            rbc_cancer=engine_rbcs(cas, CANCER), rbc_noncancer=engine_rbcs(cas, NONCANCER),
            target_organs=TOX.get(cas).target_organs))
    result = summarize("Industrial Worker", "Surface soil", chemicals, TARGETS)
    assert result.total_risk == pytest.approx(
        sum(forward_risk(cas, epc, CANCER) for cas, epc in SOIL_EPC.items()), rel=1e-12)
    assert result.hazard_index == pytest.approx(
        sum(forward_risk(cas, epc, NONCANCER) for cas, epc in SOIL_EPC.items()), rel=1e-12)
    assert set(result.organ_hazard_index) == {"Skin", "Cardiovascular", "Immune", "Developmental"}
    assert [c.analyte for c in result.primary_contributors] == ["Arsenic"]
