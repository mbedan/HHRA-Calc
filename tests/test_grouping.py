"""Project grouping fields: exposure units, depth groups, zones and temporal groups."""
import pandas as pd
import pytest

from hhra.grouping import Grouping, groups_in, select
from hhra.io.datadump import convert

from .test_datadump import COLUMNS, ROWS  # the dump fixture's shape

SETTINGS = {
    "grouping": {
        "exposure_units": {"EU-1": ["SB-01", "SD-04"], "EU-2": ["MW-02"]},
        "zones": {"A zone": ["MW-02", "MW-03"]},
        "depth_groups": {
            "Soil": [
                {"name": "Surface soil (0 to 0.5 ft bgs)", "top_min": 0, "top_max": 0,
                 "bottom_max": 0.5},
                {"name": "Mixed-zone soil (0 to 10 ft bgs)", "top_min": 0, "bottom_max": 10},
            ],
            "Sediment": [
                {"name": "Surface sediment (0 to 0.5 ft bgs)", "top_min": 0, "bottom_max": 0.5},
            ],
        },
        "temporal_groups": [
            {"name": "RI first event", "start": "2024-01-01", "end": "2024-03-31"},
            {"name": "Last two years", "start": "2024-01-01"},
        ],
    }
}


@pytest.fixture
def grouped():
    frame = pd.DataFrame(ROWS, columns=COLUMNS)
    frame["Sample Date"] = pd.to_datetime(frame["Sample Date"])
    frame["Site Name"] = "Site01"
    frame["Analytical Method"] = "SW8270C"
    frame["Analytical Group"] = "SVOCs"
    frame["Method Detection Limit"] = 0.001
    frame["Reporting Limit"] = 0.01
    return convert(frame, grouping=Grouping.from_dict(SETTINGS), drop_rejected=False)


def test_a_result_can_sit_in_more_than_one_depth_group(grouped):
    """0 to 0.5 feet is also inside the 0 to 10 foot mixed zone, and both are reported."""
    data, _ = grouped
    groups = dict(zip(data["sample_id"], data["depth_group"]))
    assert groups["SB-01-0.5"] == ("Surface soil (0 to 0.5 ft bgs); "
                                   "Mixed-zone soil (0 to 10 ft bgs)")
    assert groups["SB-01-08"] == "Mixed-zone soil (0 to 10 ft bgs)"


def test_depth_groups_are_per_medium(grouped):
    data, _ = grouped
    groups = dict(zip(data["sample_id"], data["depth_group"]))
    assert groups["SD-04"] == "Surface sediment (0 to 0.5 ft bgs)"
    assert groups["MW-02-2Q24"] == ""   # groundwater has no depth group here


def test_exposure_unit_and_zone_come_from_the_lookup(grouped):
    data, _ = grouped
    assert dict(zip(data["sample_id"], data["exposure_unit"]))["SB-01-0.5"] == "EU-1"
    assert dict(zip(data["sample_id"], data["zone"]))["MW-02-2Q24"] == "A zone"


def test_locations_missing_from_a_lookup_are_logged(grouped):
    _, log = grouped
    entry = next(e for e in log if e["action"].endswith("exposure_unit lookup"))
    assert "MW-03" in entry["locations"]


def test_temporal_groups_window_the_dataset(grouped):
    data, _ = grouped
    groups = dict(zip(data["sample_id"], data["temporal_group"]))
    assert groups["SB-01-0.5"] == "RI first event; Last two years"
    assert groups["MW-02-2Q24"] == "Last two years"


def test_select_takes_one_data_cut(grouped):
    data, _ = grouped
    cut = select(data, depth_group="Surface soil (0 to 0.5 ft bgs)", exposure_unit="EU-1",
                 medium="Soil")
    assert set(cut["sample_id"]) == {"SB-01-0.5", "SB-01-0.5B"}
    mixed = select(data, depth_group="Mixed-zone soil (0 to 10 ft bgs)", medium="Soil")
    assert set(mixed["sample_id"]) == {"SB-01-0.5", "SB-01-0.5B", "SB-01-08", "SB-01-08B"}


def test_groups_in_lists_the_cuts_a_dataset_holds(grouped):
    data, _ = grouped
    assert groups_in(data, "depth_group") == [
        "Surface soil (0 to 0.5 ft bgs)", "Mixed-zone soil (0 to 10 ft bgs)",
        "Surface sediment (0 to 0.5 ft bgs)"]


def test_settings_read_from_yaml(tmp_path):
    import yaml
    path = tmp_path / "grouping.yaml"
    path.write_text(yaml.safe_dump(SETTINGS), encoding="utf-8")
    grouping = Grouping.from_yaml(path)
    assert grouping.exposure_units["SB-01"] == "EU-1"
    soil = [g for g in grouping.depth_groups if g.medium == "Soil"]
    assert [g.name for g in soil] == ["Surface soil (0 to 0.5 ft bgs)",
                                      "Mixed-zone soil (0 to 10 ft bgs)"]


def test_the_shipped_example_settings_parse():
    from importlib import resources
    text = resources.files("hhra").joinpath("grouping_example.yaml").read_text(encoding="utf-8")
    import yaml
    grouping = Grouping.from_dict(yaml.safe_load(text))
    assert grouping.exposure_units and grouping.depth_groups and grouping.temporal_groups
