"""Reader for an ERPIMS-style data dump, shaped like Mike's tblDataDump.xlsx export.

The fixture mirrors that file's columns and its awkward cases; no site data is stored
here. The run on the real export is recorded in the pull request.
"""
import pandas as pd
import pytest

from hhra.io.datadump import convert
from hhra.reduce.duplicates import resolve_duplicates

ROWS = [
    # location, date, matrix, top, bottom, type, sample, analyte, cas, result, flag, units, best
    ("SB-01", "2024-03-01 09:00", "SO", 0, 0.5, "N", "SB-01-0.5", "Benzo(a)pyrene", "50-32-8",
     0.0056, "J", "mg/kg", "Y"),
    ("SB-01", "2024-03-01 09:00", "SO", 0, 0.5, "FD", "SB-01-0.5B", "Benzo(a)pyrene", "50-32-8",
     0.0042, "J", "mg/kg", "N"),
    ("SB-01", "2024-03-01 09:30", "SO", 7, 8, "N", "SB-01-08", "Benzene", "71-43-2",
     0.011, "U", "mg/kg", "Y"),
    ("SB-01", "2024-03-01 09:30", "SO", 7, 8, "FD", "SB-01-08B", "Benzene", "71-43-2",
     0.009, "U", "mg/kg", "N"),
    # Same sample, two spellings of its name: one sample, pooled.
    ("MW-02", "2024-04-02 10:00", "WG", 5, 35, "N", "MW-02-2Q24", "Trichloroethene", "79-01-6",
     3.2, None, "ug/L", "Y"),
    ("MW-02", "2024-04-02 10:00", "WG", 5, 35, "N", "MW-02-2q24", "Trichloroethene", "79-01-6",
     2.8, None, "ug/L", "N"),
    # Second normal sample name in one event: left alone, it can be a filtered pair.
    ("MW-03", "2024-04-03 10:00", "WG", 5, 35, "N", "MW-03-2Q24", "Arsenic", "7440-38-2",
     4.0, None, "UG/L", "Y"),
    ("MW-03", "2024-04-03 10:00", "WG", 5, 35, "N", "MW-03-2Q24FF", "Arsenic", "7440-38-2",
     1.5, None, "UG/L", "Y"),
    ("SD-04", "2024-05-04 11:00", "SE", 0, 0.5, "N", "SD-04", "Chrysene", "218-01-9",
     0.43, "R", "mg/kg", "Y"),
]
COLUMNS = ["Location Name", "Sample Date", "Matrix", "Sample Beginning Depth",
           "Sample Ending Depth", "Sample Type Code", "Sample Name", "Analyte", "CAS Number",
           "Result Value", "Result Flag", "Result Units", "BEST_RESULT"]


@pytest.fixture
def dump():
    frame = pd.DataFrame(ROWS, columns=COLUMNS)
    frame["Sample Date"] = pd.to_datetime(frame["Sample Date"])
    frame["Site Name"] = "Site01"
    frame["Analytical Method"] = "SW8270C"
    frame["Analytical Group"] = "SVOCs"
    frame["Method Detection Limit"] = 0.001
    frame["Reporting Limit"] = 0.01
    return frame


def test_matrix_becomes_a_medium(dump):
    """The depth cut is a grouping field, so the medium stays the matrix's medium."""
    data, _ = convert(dump, drop_rejected=False)
    media = dict(zip(data["sample_id"], data["medium"]))
    assert media["SB-01-0.5"] == "Soil"
    assert media["SB-01-08"] == "Soil"
    assert media["SD-04"] == "Sediment"
    assert media["MW-02-2Q24"] == "Groundwater"


def test_nondetect_flags_and_units(dump):
    data, _ = convert(dump, drop_rejected=False)
    row = data.set_index("sample_id").loc["SB-01-08"]
    assert row["detect_flag"] == "N" and row["validation_qualifier"] == "U"
    assert data.set_index("sample_id").loc["MW-03-2Q24", "units"] == "ug/L"


def test_field_duplicates_pair_on_the_sample_event(dump):
    data, _ = convert(dump, drop_rejected=False)
    parents = dict(zip(data["sample_id"], data["parent_sample_id"]))
    assert parents["SB-01-0.5B"] == "SB-01-0.5"
    assert parents["SB-01-08B"] == "SB-01-08"


def test_duplicate_rule_keeps_the_max_detect_and_the_min_limit(dump):
    data, _ = convert(dump, reportable_column=None, drop_rejected=False)
    reduced, log = resolve_duplicates(data, prefer_reportable=False)
    kept = dict(zip(reduced["sample_id"], reduced["result"]))
    assert kept["SB-01-0.5"] == 0.0056      # both detects: the higher
    assert kept["SB-01-08"] == 0.009        # both non-detects: the lower limit
    assert any(e["rule"] == "R3.3" for e in log)


def test_the_dumps_best_result_flag_wins_over_the_value_rule(dump):
    """The dump flags the normal sample, so its limit is kept over the duplicate's."""
    data, _ = convert(dump)
    reduced, _ = resolve_duplicates(data)
    assert dict(zip(reduced["sample_id"], reduced["result"]))["SB-01-08"] == 0.011


def test_further_sample_names_in_one_event_are_pooled(dump):
    """The suffixes record the analytical method, not a different sample."""
    data, log = convert(dump)
    reduced, _ = resolve_duplicates(data)
    assert list(reduced[reduced["cas_rn"] == "79-01-6"]["result"]) == [3.2]
    assert list(reduced[reduced["cas_rn"] == "7440-38-2"]["result"]) == [4.0]
    assert any(e["rule"] == "R2.6" for e in log)


def test_rejected_results_are_dropped(dump):
    data, log = convert(dump)
    assert "218-01-9" not in set(data["cas_rn"])            # the R-flagged chrysene
    assert any(e["rule"] == "R2.1" and e["rows"] == 1 for e in log)
    kept, _ = convert(dump, drop_rejected=False)
    assert "218-01-9" in set(kept["cas_rn"])


def test_reportable_flag_settles_a_split_when_asked(dump):
    """R2.6: where the dump flags one result as reportable, that flag wins."""
    frame = dump.copy()
    frame.loc[frame["Sample Name"] == "MW-02-2q24", "Sample Name"] = "MW-02-2Q24"
    frame.loc[frame["Result Value"] == 2.8, "BEST_RESULT"] = "Y"
    frame.loc[frame["Result Value"] == 3.2, "BEST_RESULT"] = "N"
    data, _ = convert(frame, reportable_column="BEST_RESULT")
    reduced, _ = resolve_duplicates(data, prefer_reportable=True)
    assert list(reduced[reduced["cas_rn"] == "79-01-6"]["result"]) == [2.8]
    data, _ = convert(frame, reportable_column=None)
    reduced, _ = resolve_duplicates(data, prefer_reportable=False)
    assert list(reduced[reduced["cas_rn"] == "79-01-6"]["result"]) == [3.2]


def test_missing_columns_are_reported(dump):
    with pytest.raises(ValueError, match="missing columns"):
        convert(dump.drop(columns=["CAS Number"]))


def test_a_field_duplicate_without_a_normal_sample_is_a_regular_sample(dump):
    """Mike, 2026-12-23: treat an unmatched field duplicate as a regular sample."""
    frame = dump[dump["Sample Name"] != "SB-01-0.5"].copy()
    data, log = convert(frame)
    row = data.set_index("sample_id").loc["SB-01-0.5B"]
    assert row["sample_type"] == "N" and row["parent_sample_id"] == "SB-01-0.5B"
    assert any(e["rule"] == "R3.3" and "regular sample" in e["action"] for e in log)
    reduced, _ = resolve_duplicates(data)
    assert 0.0042 in set(reduced["result"])
