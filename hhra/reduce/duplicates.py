"""R3.3 - Resolve field duplicates, replicates and splits against their parent sample.

A ``reportable`` column, where the source data has one, settles a split or a reanalysis
first (R2.6). Otherwise, rules decided 2026-12-10:
  * all results detected      -> maximum detected value
  * all results non-detect    -> minimum reporting limit
  * detects and non-detects   -> the detect (maximum if several)
The kept value is reported under the parent sample's ID, location and date.
"""
from __future__ import annotations

import pandas as pd

DUP_TYPES = {"FD", "FR", "SPLIT"}
KEY = ["parent_key", "cas_rn", "fraction"]


def _pick(group: pd.DataFrame, both_detects: str = "max",
          prefer_reportable: bool = True) -> pd.Series:
    # R2.6: where the source database flags one result as the reportable one, that flag
    # settles a split or a reanalysis before the value rules are applied.
    if prefer_reportable and "reportable" in group:
        flagged = group[group["reportable"].astype(str).str.upper() == "Y"]
        if len(flagged) == 1:
            return flagged.iloc[0]
        if len(flagged) > 1:
            group = flagged
    detects = group[group["detect_flag"] == "Y"]
    if len(detects):
        if both_detects == "mean" and len(detects) > 1:
            row = detects.iloc[0].copy()
            row["result"] = detects["result"].mean()
            return row
        return detects.loc[detects["result"].idxmax()]
    return group.loc[group["result"].idxmin()]


def resolve_duplicates(df: pd.DataFrame, both_detects: str = "max",
                       prefer_reportable: bool = True) -> tuple[pd.DataFrame, list[dict]]:
    """Collapse duplicate samples onto their parents. Returns (reduced data, log entries)."""
    data = df.copy()
    if "fraction" not in data:
        data["fraction"] = ""
    data["fraction"] = data["fraction"].fillna("")
    data["sample_type"] = data["sample_type"].astype(str).str.upper().str.strip()
    data["detect_flag"] = data["detect_flag"].astype(str).str.upper().str.strip()

    is_dup = data["sample_type"].isin(DUP_TYPES)
    parents = set(data.loc[~is_dup, "sample_id"])
    log: list[dict] = []

    orphan = is_dup & ~data["parent_sample_id"].isin(parents)
    for _, r in data[orphan].iterrows():
        log.append({"rule": "R3.3", "action": "kept orphan duplicate as its own sample",
                    "sample_id": r["sample_id"], "cas_rn": r["cas_rn"]})
    data.loc[orphan, "sample_type"] = "N"
    is_dup = is_dup & ~orphan

    data["parent_key"] = data["sample_id"].where(~is_dup, data["parent_sample_id"])

    kept_rows = []
    for _, group in data.groupby(KEY, sort=False, dropna=False):
        if len(group) == 1:
            kept_rows.append(group.iloc[0])
            continue
        parent = group[group["sample_type"] != "FD"]
        parent = parent[parent["sample_id"] == parent["parent_key"]]
        chosen = _pick(group, both_detects, prefer_reportable).copy()
        if len(parent):
            p = parent.iloc[0]
            for col in ("sample_id", "location_id", "sample_date", "sample_type", "parent_sample_id"):
                if col in group:
                    chosen[col] = p[col]
        kept_rows.append(chosen)
        log.append({"rule": "R3.3", "action": "resolved duplicate",
                    "sample_id": chosen["sample_id"], "cas_rn": chosen["cas_rn"],
                    "inputs": list(zip(group["sample_id"], group["result"], group["detect_flag"])),
                    "kept_result": chosen["result"], "kept_detect": chosen["detect_flag"]})

    out = pd.DataFrame(kept_rows).drop(columns="parent_key").reset_index(drop=True)
    return out, log
