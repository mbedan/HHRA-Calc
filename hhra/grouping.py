"""Project grouping fields: exposure units, depth groups, zones and temporal groups.

The analytical data dump is bare bones. Everything an assessment groups results by is a
project-specific lookup on top of it (Mike, 2026-12-23): the site, the exposure area, the
depth group (surface soil 0 to 0.5, 0 to 1 or 0 to 2 feet; mixed-zone soil 0 to 10 or 0
to 15), the aquifer or hydrostratigraphic zone, and the temporal group. They live in one
editable settings file per project, read here, and a result can belong to more than one
depth group: 0 to 0.5 feet is also inside the 0 to 10 foot mixed zone.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

#: Separator for the group list a result belongs to.
SEP = "; "


@dataclass(frozen=True)
class DepthGroup:
    """A named depth interval for one medium, in feet below ground surface."""

    name: str
    medium: str | None = None
    top_min: float | None = None
    top_max: float | None = None
    bottom_min: float | None = None
    bottom_max: float | None = None

    def matches(self, medium: str, top: float | None, bottom: float | None) -> bool:
        if self.medium and str(medium) != self.medium:
            return False
        if top is None or pd.isna(top):
            return False
        bottom = top if bottom is None or pd.isna(bottom) else bottom
        for value, low, high in ((top, self.top_min, self.top_max),
                                 (bottom, self.bottom_min, self.bottom_max)):
            if low is not None and value < low:
                return False
            if high is not None and value > high:
                return False
        return True


@dataclass(frozen=True)
class TemporalGroup:
    """A named date window, for example a sampling event or a year of monitoring."""

    name: str
    start: pd.Timestamp | None = None
    end: pd.Timestamp | None = None

    def matches(self, when: Any) -> bool:
        when = pd.to_datetime(when, errors="coerce")
        if pd.isna(when):
            return False
        if self.start is not None and when < self.start:
            return False
        if self.end is not None and when > self.end:
            return False
        return True


@dataclass
class Grouping:
    """One project's grouping settings."""

    exposure_units: dict[str, str] = field(default_factory=dict)     # location -> exposure unit
    zones: dict[str, str] = field(default_factory=dict)              # location -> aquifer/HSU zone
    sites: dict[str, str] = field(default_factory=dict)              # location -> site
    depth_groups: list[DepthGroup] = field(default_factory=list)
    temporal_groups: list[TemporalGroup] = field(default_factory=list)

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Grouping":
        raw = raw.get("grouping", raw) or {}
        depth = []
        for medium, groups in (raw.get("depth_groups") or {}).items():
            for g in groups:
                depth.append(DepthGroup(
                    name=g["name"], medium=medium,
                    top_min=_num(g.get("top_min")), top_max=_num(g.get("top_max")),
                    bottom_min=_num(g.get("bottom_min")), bottom_max=_num(g.get("bottom_max"))))
        temporal = [TemporalGroup(name=g["name"],
                                  start=pd.to_datetime(g.get("start"), errors="coerce"),
                                  end=pd.to_datetime(g.get("end"), errors="coerce"))
                    for g in (raw.get("temporal_groups") or [])]
        return cls(
            exposure_units=_lookup(raw.get("exposure_units")),
            zones=_lookup(raw.get("zones")),
            sites=_lookup(raw.get("sites")),
            depth_groups=depth,
            temporal_groups=temporal,
        )

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Grouping":
        with open(path, encoding="utf-8") as fh:
            return cls.from_dict(yaml.safe_load(fh) or {})

    def apply(self, data: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
        """Add the grouping columns to a dataset. Returns (dataset, log entries)."""
        out = data.copy()
        log: list[dict] = []
        locations = out["location_id"].astype(str).str.strip().str.upper()

        for column, lookup, rule in (("exposure_unit", self.exposure_units, "R6.1"),
                                     ("zone", self.zones, "R5.4"),
                                     ("site_id", self.sites, "R1.2")):
            if not lookup:
                continue
            mapped = locations.map(lookup)
            missing = sorted(set(locations[mapped.isna()]))
            if missing:
                log.append({"rule": rule, "action": f"location not in the {column} lookup",
                            "locations": missing[:20], "count": len(missing)})
            out[column] = mapped.fillna(out[column]) if column in out else mapped

        if self.depth_groups:
            out["depth_group"] = [
                SEP.join(g.name for g in self.depth_groups if g.matches(m, t, b))
                for m, t, b in zip(out.get("medium", ""), out.get("depth_top_ft"),
                                   out.get("depth_bottom_ft"))]
            ungrouped = int((out["depth_group"] == "").sum())
            if ungrouped:
                log.append({"rule": "R5.2", "action": "result outside every depth group",
                            "rows": ungrouped})
        if self.temporal_groups:
            out["temporal_group"] = [
                SEP.join(g.name for g in self.temporal_groups if g.matches(d))
                for d in out.get("sample_date")]
            ungrouped = int((out["temporal_group"] == "").sum())
            if ungrouped:
                log.append({"rule": "R5.4", "action": "result outside every temporal group",
                            "rows": ungrouped})
        return out, log


def select(data: pd.DataFrame, depth_group: str | None = None, exposure_unit: str | None = None,
           zone: str | None = None, temporal_group: str | None = None,
           medium: str | None = None) -> pd.DataFrame:
    """The rows of one data cut, ready for ProUCL input or an EPC.

    Depth and temporal groups are matched inside the list a result carries, because one
    result can sit in several groups.
    """
    out = data
    for column, value in (("exposure_unit", exposure_unit), ("zone", zone), ("medium", medium)):
        if value is not None:
            out = out[out[column].astype(str) == value]
    for column, value in (("depth_group", depth_group), ("temporal_group", temporal_group)):
        if value is not None:
            names = out[column].fillna("").astype(str).str.split(SEP.strip())
            out = out[names.apply(lambda items: value in [i.strip() for i in items])]
    return out


def groups_in(data: pd.DataFrame, column: str) -> list[str]:
    """Every group name present in a list column, in the order they first appear."""
    seen: dict[str, None] = {}
    for value in data.get(column, pd.Series(dtype=str)).fillna("").astype(str):
        for name in value.split(SEP.strip()):
            name = name.strip()
            if name:
                seen.setdefault(name, None)
    return list(seen)


def _lookup(raw: Any) -> dict[str, str]:
    """Read a lookup written either as location: value, or as value: [locations]."""
    if not raw:
        return {}
    out: dict[str, str] = {}
    for key, value in raw.items():
        if isinstance(value, (list, tuple, set)):
            for location in value:
                out[str(location).strip().upper()] = str(key)
        else:
            out[str(key).strip().upper()] = str(value)
    return out


def _num(value: Any) -> float | None:
    return None if value is None or value == "" else float(value)
