"""Toxicity and exposure-factor libraries (spec: 'Libraries the engine needs').

Both libraries are editable Excel files in a run; the dataclasses here are what the
RBC and risk modules see. Dermal toxicity values are always derived from the oral
values and GIABS, never read, and the oral-to-dermal adjustment is applied once
(decided by Mike, 2026-12-20).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

MISSING = {"--", "-", "", "NA", "N/A", "missing", None}


def _num(value: Any) -> float | None:
    """Return a float, or None for the blanks a criteria table uses ('--', '-', '')."""
    if isinstance(value, str):
        value = value.strip()
    if value in MISSING:
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out


@dataclass(frozen=True)
class ToxValue:
    """Toxicity criteria for one chemical, keyed on CAS number."""

    cas_rn: str
    analyte: str = ""
    rfd: float | None = None             # mg/kg-day, oral
    csf: float | None = None             # (mg/kg-day)-1, oral
    giabs: float = 1.0                   # gastrointestinal absorption, unitless
    abs_d: float | None = None           # dermal absorption from soil, unitless
    rfc: float | None = None             # mg/m3, inhalation
    iur: float | None = None             # (ug/m3)-1, inhalation
    kp: float | None = None              # cm/hr
    fa: float | None = None              # unitless
    tau: float | None = None             # hr/event, lag time
    b: float | None = None               # unitless
    t_star: float | None = None          # hours
    rfd_source: str = ""
    rfd_source_date: str = ""
    csf_source: str = ""
    csf_source_date: str = ""
    target_organs: tuple[str, ...] = ()

    @property
    def rfd_dermal(self) -> float | None:
        """Dermal RfD = oral RfD x GIABS (RAGS E). Applied once."""
        return None if self.rfd is None else self.rfd * self.giabs

    @property
    def csf_dermal(self) -> float | None:
        """Dermal CSF = oral CSF / GIABS (RAGS E). Applied once."""
        return None if self.csf is None else self.csf / self.giabs


@dataclass(frozen=True)
class ExposureFactors:
    """Exposure factors for one receptor, medium and route.

    ``ir`` is mg/day for soil and sediment, L/day for water ingestion. ``cf`` converts
    the medium's units to mg/mg (1E-06 kg/mg for soil, 0.001 mg/ug for water).
    """

    receptor: str
    medium: str
    route: str
    ef: float                            # days/year
    ed: float                            # years
    bw: float                            # kg
    at_n: float                          # days
    at_c: float                          # days
    cf: float = 1e-06
    ir: float | None = None              # mg/day or L/day
    fi: float = 1.0
    rba: float = 1.0
    sa: float | None = None              # cm2/day or cm2
    af: float | None = None              # mg/cm2, soil adherence
    ev: float = 1.0                      # events/day
    t_event: float | None = None         # hours/event
    cf2: float = 0.001                   # L/cm3, water dermal
    age_adjusted_intake: float | None = None   # IF-res-adj, (mg-yr)/(kg-day)
    age_adjusted_dermal: float | None = None   # DF-res-adj, (cm2-mg-yr)/(kg-day)
    description: str = ""

    def key(self) -> tuple[str, str, str]:
        return (self.receptor, self.medium, self.route)


def age_adjusted_intake(child: ExposureFactors, adult: ExposureFactors) -> float:
    """IF-res-adj = sum over age groups of EF x ED x IR / BW."""
    return (child.ef * child.ed * child.ir / child.bw) + (adult.ef * adult.ed * adult.ir / adult.bw)


def age_adjusted_dermal(child: ExposureFactors, adult: ExposureFactors) -> float:
    """DF-res-adj = sum over age groups of EF x ED x SA x AF / BW."""
    return (child.ef * child.ed * child.sa * child.af / child.bw) + (
        adult.ef * adult.ed * adult.sa * adult.af / adult.bw
    )


@dataclass
class ToxicityLibrary:
    values: dict[str, ToxValue] = field(default_factory=dict)

    def get(self, cas_rn: str) -> ToxValue | None:
        return self.values.get(str(cas_rn).strip())

    @classmethod
    def from_records(cls, records: Iterable[dict[str, Any]]) -> "ToxicityLibrary":
        out: dict[str, ToxValue] = {}
        for row in records:
            cas = str(row.get("cas_rn", "")).strip()
            if not cas:
                continue
            organs = row.get("target_organs") or ()
            if isinstance(organs, str):
                organs = tuple(o.strip() for o in organs.split(";") if o.strip() and o.strip() != "--")
            giabs = _num(row.get("giabs"))
            out[cas] = ToxValue(
                cas_rn=cas,
                analyte=str(row.get("analyte", "") or ""),
                rfd=_num(row.get("rfd")),
                csf=_num(row.get("csf")),
                giabs=1.0 if giabs is None else giabs,
                abs_d=_num(row.get("abs_d")),
                rfc=_num(row.get("rfc")),
                iur=_num(row.get("iur")),
                kp=_num(row.get("kp")),
                fa=_num(row.get("fa")),
                tau=_num(row.get("tau")),
                b=_num(row.get("b")),
                t_star=_num(row.get("t_star")),
                rfd_source=str(row.get("rfd_source", "") or ""),
                rfd_source_date=str(row.get("rfd_source_date", "") or ""),
                csf_source=str(row.get("csf_source", "") or ""),
                csf_source_date=str(row.get("csf_source_date", "") or ""),
                target_organs=tuple(organs),
            )
        return cls(out)

    @classmethod
    def from_excel(cls, path: str | Path, sheet: str = "Toxicity") -> "ToxicityLibrary":
        import pandas as pd

        frame = pd.read_excel(path, sheet_name=sheet)
        frame.columns = [str(c).strip().lower().replace(" ", "_") for c in frame.columns]
        return cls.from_records(frame.to_dict("records"))


@dataclass
class ExposureLibrary:
    factors: dict[tuple[str, str, str], ExposureFactors] = field(default_factory=dict)

    def get(self, receptor: str, medium: str, route: str) -> ExposureFactors | None:
        return self.factors.get((receptor, medium, route))

    def receptors(self, medium: str | None = None) -> list[str]:
        seen = [k[0] for k in self.factors if medium is None or k[1] == medium]
        return sorted(dict.fromkeys(seen))

    @classmethod
    def from_records(cls, records: Iterable[dict[str, Any]]) -> "ExposureLibrary":
        out: dict[tuple[str, str, str], ExposureFactors] = {}
        for row in records:
            factors = ExposureFactors(
                receptor=str(row["receptor"]).strip(),
                medium=str(row["medium"]).strip(),
                route=str(row["route"]).strip(),
                ef=float(row["ef"]),
                ed=float(row["ed"]),
                bw=float(row["bw"]),
                at_n=float(row["at_n"]),
                at_c=float(row["at_c"]),
                cf=float(row.get("cf", 1e-06) or 1e-06),
                ir=_num(row.get("ir")),
                fi=float(row.get("fi", 1) or 1),
                rba=float(row.get("rba", 1) or 1),
                sa=_num(row.get("sa")),
                af=_num(row.get("af")),
                ev=float(row.get("ev", 1) or 1),
                t_event=_num(row.get("t_event")),
                cf2=float(row.get("cf2", 0.001) or 0.001),
                age_adjusted_intake=_num(row.get("age_adjusted_intake")),
                age_adjusted_dermal=_num(row.get("age_adjusted_dermal")),
                description=str(row.get("description", "") or ""),
            )
            out[factors.key()] = factors
        return cls(out)

    @classmethod
    def from_excel(cls, path: str | Path, sheet: str = "ExposureFactors") -> "ExposureLibrary":
        import pandas as pd

        frame = pd.read_excel(path, sheet_name=sheet)
        frame.columns = [str(c).strip().lower().replace(" ", "_") for c in frame.columns]
        return cls.from_records(frame.to_dict("records"))
