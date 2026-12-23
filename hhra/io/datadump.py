"""Read an ERPIMS-style analytical data dump into the HHRA-Calc input schema.

Mike's example export (``tblDataDump.xlsx``) is one row per result with the columns
below. It has no parent-sample column, so field duplicates are paired on the sample
event: location, date, matrix and depth interval. Everything else is a rename, a unit
tidy-up or a flag translation; no result is changed here, and every assumption the
reader makes is written to its log.

The dump is bare bones. Exposure units, depth groups, zones and temporal groups are
project-specific lookups: pass a :class:`hhra.grouping.Grouping` and they are added here,
otherwise the dataset carries the medium and the raw depths alone.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd

if TYPE_CHECKING:  # pragma: no cover
    from ..grouping import Grouping

#: Dump column -> template field.
COLUMNS = {
    "Site Name": "site_id",
    "Location Name": "location_id",
    "Sample Date": "sample_date",
    "Sample Beginning Depth": "depth_top_ft",
    "Sample Ending Depth": "depth_bottom_ft",
    "Sample Type Code": "sample_type",
    "Sample Name": "sample_id",
    "Analytical Method": "method",
    "Analyte": "analyte",
    "Result Value": "result",
    "Result Flag": "validation_qualifier",
    "Result Units": "units",
    "CAS Number": "cas_rn",
    "Method Detection Limit": "mdl",
    "Reporting Limit": "rl",
}

#: Matrix code -> medium. Depth cuts are a grouping field, not part of the medium.
MATRIX_MEDIUM = {
    "SO": "Soil",
    "SE": "Sediment",
    "WG": "Groundwater",
    "WS": "Surface water",
    "GS": "Soil gas",
    "WD": "Tap water",
    "AI": "Indoor air",
    "AO": "Outdoor air",
}

#: Qualifiers that mark a non-detect (R2.2); the result then carries the limit.
NONDETECT_FLAGS = {"U", "UJ"}

UNIT_FIXES = {"UG/M3": "ug/m3", "MG/L": "mg/L", "UG/L": "ug/L", "MG/KG": "mg/kg",
              "PERCENT": "percent", "MOL %": "mol %"}


def read_dump(path: str | Path, sheet: int | str = 0, grouping: "Grouping | None" = None,
              reportable_column: str | None = "BEST_RESULT") -> tuple[pd.DataFrame, list[dict]]:
    """Read the dump and return (dataset in template fields, log entries)."""
    frame = pd.read_excel(path, sheet_name=sheet)
    return convert(frame, grouping=grouping, reportable_column=reportable_column)


def convert(frame: pd.DataFrame, grouping: "Grouping | None" = None,
            reportable_column: str | None = "BEST_RESULT") -> tuple[pd.DataFrame, list[dict]]:
    """Convert a dump frame into the template fields, with the project's grouping fields."""
    log: list[dict] = []
    missing = [c for c in COLUMNS if c not in frame.columns]
    if missing:
        raise ValueError(f"Data dump is missing columns: {', '.join(missing)}")

    data = frame.rename(columns=COLUMNS)[list(COLUMNS.values())].copy()
    data["matrix"] = frame["Matrix"].astype(str).str.strip().str.upper()
    if reportable_column and reportable_column in frame.columns:
        # The dump's own best-result flag. R2.6 uses it to settle a split or a
        # reanalysis; set reportable_column=None to judge on the values alone.
        data["reportable"] = frame[reportable_column]
    data["analytical_group"] = frame.get("Analytical Group")

    unknown = sorted(set(data["matrix"]) - set(MATRIX_MEDIUM))
    if unknown:
        log.append({"rule": "R1.2", "action": "matrix code not mapped to a medium",
                    "matrix": unknown, "rows": int(data["matrix"].isin(unknown).sum())})
    data["medium"] = data["matrix"].map(MATRIX_MEDIUM)

    data["units"] = data["units"].astype(str).str.strip().replace(UNIT_FIXES)
    data["validation_qualifier"] = data["validation_qualifier"].fillna("").astype(str).str.strip()
    data["lab_qualifier"] = ""
    data["detect_flag"] = (~data["validation_qualifier"].isin(NONDETECT_FLAGS)).map(
        {True: "Y", False: "N"})
    data["fraction"] = "T"
    data["exclude"] = ""
    data["exclude_reason"] = ""
    data["result"] = pd.to_numeric(data["result"], errors="coerce")
    unreadable = int(data["result"].isna().sum())
    if unreadable:
        log.append({"rule": "R1.1", "action": "result value not numeric", "rows": unreadable})

    data["sample_type"] = data["sample_type"].astype(str).str.strip().str.upper()
    parents, splits = _parent_sample_ids(data, log)
    data["parent_sample_id"] = parents
    # A second normal sample name in one event (a split, a second laboratory, or a name
    # that differs only in letter case) is treated as a replicate of that event's normal
    # sample, so R3.3 collapses it with the rest. R2.6 then has a single result to judge.
    data.loc[splits, "sample_type"] = "FR"

    rejected = int((data["validation_qualifier"] == "R").sum())
    if rejected:
        log.append({"rule": "R2.1", "action": "rejected results present, dropped downstream",
                    "rows": rejected})
    log.append({"rule": "R1.1", "action": "read data dump", "rows": int(len(data)),
                "media": sorted(data["medium"].dropna().unique().tolist())})
    data = data.reset_index(drop=True)
    if grouping is not None:
        data, group_log = grouping.apply(data)
        log += group_log
    return data, log


def _parent_sample_ids(data: pd.DataFrame, log: list[dict]) -> tuple[pd.Series, pd.Series]:
    """Pair each field duplicate with the normal sample from the same sample event.

    The dump carries no parent-sample column, so the event is location, date, matrix and
    depth interval. Sample names in one event that differ only in letter case are the
    same sample and are pooled. Names that differ otherwise (a ``_EMAX`` or ``FF``
    suffix, say) are left as separate samples and logged: they can be a second
    laboratory, a split, or a filtered and unfiltered pair, and only the project knows
    which. Pooling them would quietly average a dissolved result with a total one.

    Returns the parent sample id per row and a mask of the rows pooled into another name.
    """
    # Normalise before keying: a dump mixes 7 and 7.0 in the same depth column, and a
    # string key built from the raw values would split one sample event in two.
    parts = [
        data["location_id"].astype(str).str.strip().str.upper(),
        pd.to_datetime(data["sample_date"], errors="coerce").astype(str),
        data["matrix"].astype(str).str.strip().str.upper(),
        pd.to_numeric(data["depth_top_ft"], errors="coerce").round(3).astype(str),
        pd.to_numeric(data["depth_bottom_ft"], errors="coerce").round(3).astype(str),
    ]
    data = data.assign(_event=parts[0].str.cat(parts[1:], sep="|"))
    names = data["sample_id"].astype(str)
    is_dup = data["sample_type"] == "FD"
    normals = data[~is_dup].assign(_upper=names[~is_dup].str.upper())
    # One name per event for the field duplicates to hang off, and one canonical spelling
    # per sample name so that case variants of the same name pool together.
    event_parent = normals.groupby("_event")["sample_id"].agg(
        lambda n: sorted(set(n), key=lambda x: (str(x).upper(), str(x)))[0])
    canonical = normals.groupby("_upper")["sample_id"].agg(lambda n: sorted(set(n))[0])

    parents = names.where(~is_dup, "").copy()
    parents[is_dup] = data.loc[is_dup, "_event"].map(event_parent).fillna("")
    parents[~is_dup] = names[~is_dup].str.upper().map(canonical).fillna(names[~is_dup])
    splits = (~is_dup) & (parents != names)
    orphans = int((is_dup & (parents == "")).sum())
    if orphans:
        log.append({"rule": "R3.3", "action": "field duplicate with no normal sample in its event",
                    "rows": orphans})
    if splits.any():
        log.append({"rule": "R1.1", "action": "sample names differing only in letter case, pooled",
                    "rows": int(splits.sum()), "events": int(data.loc[splits, "_event"].nunique())})
    distinct = data[~is_dup].assign(_u=names[~is_dup].str.upper()).groupby("_event")["_u"].nunique()
    several = distinct[distinct > 1]
    if len(several):
        log.append({"rule": "R2.6", "action": "sample event with more than one normal sample name, "
                                              "left as separate samples for review",
                    "events": int(len(several)),
                    "examples": sorted(several.index)[:5]})
    return parents, splits
