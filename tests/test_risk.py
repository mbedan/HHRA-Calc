"""Risk, hazard and totals checked against the T3 and Risk Summary tabs."""
import pytest

from hhra.rbc import CANCER, NONCANCER, Targets, combine, dermal_soil_rbc, ingestion_rbc
from hhra.risk import (ChemicalResult, cumulative, format_contribution,
                       format_cumulative_risk, format_hazard_index, organ_hazard_table,
                       summarize)

from .workbook_fixtures import SURFACE_SOIL_EPC, exposure, toxicity

TARGETS = Targets(tr=1e-06, thq=1.0)


def scenario(receptor, medium="Surface Soil"):
    tox, exp = toxicity(), exposure()
    chemicals = []
    for cas, epc in SURFACE_SOIL_EPC.items():
        value = tox.get(cas)
        rbc = {}
        for endpoint in (CANCER, NONCANCER):
            rbc[endpoint] = combine(
                ingestion_rbc(value, exp.get(receptor, "Soil", "ingestion"), endpoint, TARGETS),
                dermal_soil_rbc(value, exp.get(receptor, "Soil", "dermal"), endpoint, TARGETS))
        chemicals.append(ChemicalResult(
            cas_rn=cas, analyte=value.analyte, epc=epc, epc_units="mg/kg",
            rbc_cancer=rbc[CANCER], rbc_noncancer=rbc[NONCANCER],
            target_organs=value.target_organs))
    return summarize(receptor, medium, chemicals, TARGETS)


@pytest.mark.parametrize("receptor,total_risk,hazard_index", [
    # T3 SO 0-0.5 IAH1, rows 12: Total Risk and Hazard Index per receptor block.
    ("Industrial Worker", 2.4837627950097844e-05, 0.35344559402283104),
    ("Resident", 8.684455634246576e-05, 3.788414244286149),
    ("Construction Worker", 2.944828841976517e-06, 1.0476411334589042),
])
def test_surface_soil_totals_match_workbook(receptor, total_risk, hazard_index):
    result = scenario(receptor)
    assert result.total_risk == pytest.approx(total_risk, rel=1e-12)
    assert result.hazard_index == pytest.approx(hazard_index, rel=1e-12)


def test_chemical_risk_and_contribution_match_workbook():
    """PFOA drives industrial worker surface soil risk (Risk Summary row 11)."""
    pfoa = next(c for c in scenario("Industrial Worker").chemicals if c.cas_rn == "335-67-1")
    assert pfoa.risk == pytest.approx(2.4710622309197648e-05, rel=1e-12)
    assert pfoa.hq == pytest.approx(0.07871415525114156, rel=1e-12)
    assert pfoa.risk_contribution == pytest.approx(0.9948865631953515, rel=1e-12)


def test_primary_contributors_match_the_summary_table():
    assert [c.analyte for c in scenario("Industrial Worker").primary_contributors] == [
        "Perfluorooctanoic acid (PFOA)"]
    resident = {c.analyte for c in scenario("Resident").primary_contributors}
    assert resident == {"Perfluorooctanoic acid (PFOA)", "Perfluorodecanoic acid (PFDA)"}


def test_small_contributions_print_as_the_tables_do():
    assert format_contribution(None) == "--"
    assert format_contribution(0.0005) == "<0.1%"
    assert format_contribution(0.5219652033855767) == "52.2%"


def test_target_organ_table_only_where_the_hazard_index_exceeds_one():
    assert organ_hazard_table(scenario("Industrial Worker")) == []
    rows = organ_hazard_table(scenario("Resident"))
    # PFDA alone (liver, HQ 1.98) outranks the developmental effects group.
    assert rows[0]["target_organ"] == "Liver"
    assert rows[0]["hazard_index"] == pytest.approx(
        sum(c.hq for c in scenario("Resident").chemicals
            if "Liver" in c.target_organs and c.hq))
    assert "Perfluorodecanoic acid (PFDA)" in rows[0]["copcs"]
    assert [r["target_organ"] for r in rows[:2]] == ["Liver", "Developmental"]


def test_cumulative_combinations_come_from_the_run():
    soil = scenario("Resident", medium="Surface Soil")
    water = scenario("Resident", medium="Groundwater")
    out = cumulative([soil, water], {"Surface soil and groundwater": ["Surface Soil", "Groundwater"]})
    assert out["Surface soil and groundwater"]["total_risk"] == pytest.approx(
        soil.total_risk + water.total_risk)
    assert cumulative([soil, water], {"Sediment and surface water": ["Sediment"]}) == {}


@pytest.mark.parametrize("value,text", [
    # Cumulative values print to one significant figure (Mike, 2026-12-21).
    (8.684455634246576e-05, "9E-05"),
    (2.4837627950097844e-05, "2E-05"),
    (2.944828841976517e-06, "3E-06"),
    (None, "--"),
])
def test_cumulative_risk_prints_to_one_significant_figure(value, text):
    assert format_cumulative_risk(value) == text


@pytest.mark.parametrize("value,text", [
    (3.788414244286149, "4"),
    (1.0476411334589042, "1"),
    (0.35344559402283104, "0.4"),
    (147.58654472660257, "100"),
    (0.043233849476678084, "0.04"),
    (None, "--"),
])
def test_hazard_index_prints_to_one_significant_figure(value, text):
    assert format_hazard_index(value) == text


def test_rounding_is_display_only():
    """Stored values keep full precision so totals and contributions still add up."""
    result = scenario("Resident")
    assert result.hazard_index == pytest.approx(3.788414244286149, rel=1e-12)
    assert format_hazard_index(result.hazard_index) == "4"
    assert sum(c.hq_contribution for c in result.chemicals if c.hq_contribution) == pytest.approx(1.0)


def test_cumulative_rows_carry_their_printed_text():
    soil = scenario("Resident", medium="Surface Soil")
    out = cumulative([soil], {"Surface soil": ["Surface Soil"]})["Surface soil"]
    assert out["total_risk_text"] == "9E-05" and out["hazard_index_text"] == "4"


@pytest.mark.parametrize("value,risk_text,hq_text", [
    # Chemical rows carry two significant figures (Mike, 2026-12-23).
    (2.4710622309197648e-05, "2.5E-05", "2.5E-05"),
    (8.684455634246576e-05, "8.7E-05", "8.7E-05"),
    (0.07871415525114156, "7.9E-02", "0.079"),
    (1.9774200913242006, "2.0E+00", "2.0"),
    (None, "--", "--"),
])
def test_chemical_rows_print_to_two_significant_figures(value, risk_text, hq_text):
    from hhra.risk import format_chemical_hq, format_chemical_risk
    assert format_chemical_risk(value) == risk_text
    assert format_chemical_hq(value) == hq_text


def test_the_rows_round_but_the_stored_values_do_not():
    """Only the summary tables round; the data and EPC tables print what the engine holds."""
    from hhra.risk import format_chemical_hq, format_chemical_risk
    result = scenario("Industrial Worker")
    pfoa = next(c for c in result.chemicals if c.cas_rn == "335-67-1")
    assert pfoa.risk == pytest.approx(2.4710622309197648e-05, rel=1e-12)
    assert format_chemical_risk(pfoa.risk) == "2.5E-05"
    assert format_chemical_hq(pfoa.hq) == "0.079"
    assert format_cumulative_risk(result.total_risk) == "2E-05"
