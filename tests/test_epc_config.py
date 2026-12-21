import pytest

from hhra.config import load_config, resolve_target_hq
from hhra.epc import select_epc


def test_epc_max_of_suggested_ucls():
    e = select_epc([3.1, 4.2], max_detect=10, n_results=12, n_detects=9)
    assert e.value == 4.2 and "UCL" in e.basis


def test_epc_capped_at_max_detect():
    assert select_epc([12.0], max_detect=10, n_results=12, n_detects=9).basis == "Max detect (UCL > max)"


def test_epc_insufficient_data():
    assert select_epc([1.0], max_detect=2, n_results=6, n_detects=6).value == 2


def test_epc_default_thresholds_follow_proucl_guidance():
    """4 detections and 10 results (ProUCL 5.2 user's guide, USEPA 2022)."""
    assert select_epc([1.0], max_detect=2, n_results=10, n_detects=4).value == 1.0
    assert select_epc([1.0], max_detect=2, n_results=9, n_detects=4).value == 2
    assert select_epc([1.0], max_detect=2, n_results=10, n_detects=3).value == 2


def test_epc_thresholds_are_configurable():
    """A site that derives a UCL from 8 results sets the threshold for that run."""
    cfg = load_config()["epc"]
    assert cfg["min_results_for_ucl"] == 10 and cfg["min_detects_for_ucl"] == 4
    assert select_epc([1.0], max_detect=2, n_results=8, n_detects=4, min_results=8).value == 1.0


def test_epc_override_needs_reason():
    with pytest.raises(ValueError):
        select_epc([1.0], 2, 12, 9, override=1.5)


def test_thq_is_asked_when_unset():
    cfg = load_config()
    assert cfg["target_hq"] is None
    answers = iter(["0.5", "0.1"])
    assert resolve_target_hq(cfg, ask=lambda _: next(answers)) == 0.1


def test_thq_from_config_validated(tmp_path):
    p = tmp_path / "config.yaml"
    p.write_text("target_hq: 1\n")
    assert resolve_target_hq(load_config(p), ask=lambda _: pytest.fail("should not ask")) == 1.0


def test_template_builds(tmp_path):
    from hhra.io.template import build_template
    import openpyxl
    path = build_template(tmp_path / "t.xlsx")
    ws = openpyxl.load_workbook(path)["Data"]
    assert ws.cell(1, 1).value == "site_id*"
