"""RBC equations checked against Prelim_RiskCalcs.xlsx (All RBCs tab, soil columns)."""
import pytest

from hhra.rbc import CANCER, NONCANCER, Targets, combine, dermal_soil_rbc, ingestion_rbc

from .workbook_fixtures import exposure, toxicity

TARGETS = Targets(tr=1e-06, thq=1.0)
PFOS, PFOA, PFBA, PFDA = "1763-23-1", "335-67-1", "375-22-4", "335-76-2"


def rbcs(receptor, cas, endpoint):
    tox, exp = toxicity().get(cas), exposure()
    ing = ingestion_rbc(tox, exp.get(receptor, "Soil", "ingestion"), endpoint, TARGETS)
    der = dermal_soil_rbc(tox, exp.get(receptor, "Soil", "dermal"), endpoint, TARGETS)
    return ing, der


@pytest.mark.parametrize("receptor,cas,endpoint,route,expected", [
    # Workbook columns D, E, F and G of the Soil IW block.
    ("Industrial Worker", PFOS, CANCER, "ingestion", 0.08279493670886076),
    ("Industrial Worker", PFOS, NONCANCER, "ingestion", 0.1168),
    ("Industrial Worker", PFOS, CANCER, "dermal", 0.11438292538248888),
    ("Industrial Worker", PFOS, NONCANCER, "dermal", 0.16136162687886826),
])
def test_route_rbcs_match_workbook(receptor, cas, endpoint, route, expected):
    ing, der = rbcs(receptor, cas, endpoint)
    got = ing.value if route == "ingestion" else der.value
    assert got == pytest.approx(expected, rel=1e-12)


@pytest.mark.parametrize("receptor,cas,endpoint,expected", [
    ("Industrial Worker", PFOS, CANCER, 0.048029362765025035),
    ("Industrial Worker", PFOS, NONCANCER, 0.06775570818637461),
    ("Industrial Worker", PFBA, NONCANCER, 1168.0),
    ("Construction Worker", PFBA, NONCANCER, 353.93939393939394),
    ("Construction Worker", PFOS, CANCER, 0.4050950011197587),
    ("Construction Worker", PFOA, NONCANCER, 0.006857679661813058),
    ("Recreational User", PFBA, NONCANCER, 993.6111111111111),
    ("Recreational User", PFDA, NONCANCER, 0.0013280907720525448),
    # Resident: cancer uses IF/DF-res-adj, noncancer the child's own factors.
    ("Resident", PFBA, NONCANCER, 78.21428571428571),
    ("Resident", PFDA, NONCANCER, 0.0001264273591114293),
    ("Resident", PFOA, CANCER, 1.8518415168662173e-05),
    ("Resident", PFOS, CANCER, 0.013736444669412703),
])
def test_combined_rbcs_match_workbook(receptor, cas, endpoint, expected):
    ing, der = rbcs(receptor, cas, endpoint)
    assert combine(ing, der) == pytest.approx(expected, rel=1e-12)


def test_missing_criterion_gives_no_rbc_and_drops_out_of_the_combination():
    ing, der = rbcs("Industrial Worker", PFBA, CANCER)   # PFBA has no CSF
    assert ing.value is None and ing.basis == "No oral CSF"
    assert combine(ing, der) is None


def test_no_dermal_absorption_factor_means_no_dermal_route():
    _, der = rbcs("Industrial Worker", PFBA, NONCANCER)  # PFBA has no ABS_d
    assert der.value is None and "absorption" in der.basis


def test_dermal_adjustment_applied_once():
    """GIABS below 1 adjusts the dermal criterion once, not twice (Mike, 2026-12-20)."""
    from hhra.libraries import ToxValue
    tox = ToxValue(cas_rn="x", rfd=0.001, csf=2.0, giabs=0.5, abs_d=0.1)
    assert tox.rfd_dermal == pytest.approx(0.0005)
    assert tox.csf_dermal == pytest.approx(4.0)


def test_target_hq_scales_noncancer_rbcs():
    tox, exp = toxicity().get(PFBA), exposure()
    factors = exp.get("Industrial Worker", "Soil", "ingestion")
    at_1 = ingestion_rbc(tox, factors, NONCANCER, Targets(thq=1.0)).value
    at_0_1 = ingestion_rbc(tox, factors, NONCANCER, Targets(thq=0.1)).value
    assert at_0_1 == pytest.approx(at_1 / 10)
