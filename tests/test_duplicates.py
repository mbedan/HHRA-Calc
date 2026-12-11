import pandas as pd

from hhra.reduce import resolve_duplicates

COLS = ["sample_id", "parent_sample_id", "sample_type", "location_id", "sample_date",
        "cas_rn", "fraction", "result", "detect_flag"]


def frame(rows):
    return pd.DataFrame(rows, columns=COLS)


def one(parent, dup):
    df = frame([["S1", "", "N", "L1", "2026-05-14", "71-43-2", "T", *parent],
                ["S1-FD", "S1", "FD", "L1", "2026-05-14", "71-43-2", "T", *dup]])
    out, log = resolve_duplicates(df)
    assert len(out) == 1 and out.loc[0, "sample_id"] == "S1" and out.loc[0, "sample_type"] == "N"
    return out.loc[0, "result"], out.loc[0, "detect_flag"], log


def test_both_detects_takes_max():
    assert one((1.0, "Y"), (2.5, "Y"))[:2] == (2.5, "Y")


def test_both_nondetects_takes_min():
    assert one((0.5, "N"), (0.2, "N"))[:2] == (0.2, "N")


def test_detect_beats_nondetect_even_if_lower():
    assert one((5.0, "N"), (0.3, "Y"))[:2] == (0.3, "Y")
    assert one((0.3, "Y"), (5.0, "N"))[:2] == (0.3, "Y")


def test_resolution_is_logged():
    *_, log = one((1.0, "Y"), (2.0, "Y"))
    assert log and log[0]["rule"] == "R3.3"


def test_non_duplicate_rows_untouched_and_orphan_kept():
    df = frame([["S2", "", "N", "L2", "2026-05-14", "7440-38-2", "T", 8.4, "Y"],
                ["S9-FD", "S9", "FD", "L9", "2026-05-14", "7440-38-2", "T", 3.0, "Y"]])
    out, log = resolve_duplicates(df)
    assert len(out) == 2
    assert any("orphan" in e["action"] for e in log)


def test_analytes_resolved_independently():
    df = frame([["S1", "", "N", "L1", "d", "A", "T", 1.0, "Y"],
                ["S1-FD", "S1", "FD", "L1", "d", "A", "T", 2.0, "Y"],
                ["S1", "", "N", "L1", "d", "B", "T", 0.1, "N"],
                ["S1-FD", "S1", "FD", "L1", "d", "B", "T", 0.4, "Y"]])
    out, _ = resolve_duplicates(df)
    got = dict(zip(out["cas_rn"], zip(out["result"], out["detect_flag"])))
    assert got == {"A": (2.0, "Y"), "B": (0.4, "Y")}
