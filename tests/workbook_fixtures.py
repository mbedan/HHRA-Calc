"""Libraries taken from Prelim_RiskCalcs.xlsx, used to check the engine against it.

Toxicity values are the RSL 11/2024 vintage on that workbook's ToxicityCriteria tab;
soil exposure factors are its 6-2_Soil tab (DTSC 2019/2025).
"""
from hhra.libraries import ExposureLibrary, ToxicityLibrary

TOX_RECORDS = [
    # cas, analyte, rfd, csf, giabs, abs_d, kp, fa, tau, b, t_star
    dict(cas_rn="375-22-4", analyte="Perfluorobutanoic acid (PFBA)", rfd=0.001, csf="--",
         giabs=1, abs_d="--", kp=0.00406193082441, fa=1, tau=1.6605377365907,
         b=0.02285420200373, t_star=3.98529056781767, target_organs="Liver; Thyroid"),
    dict(cas_rn="335-76-2", analyte="Perfluorodecanoic acid (PFDA)", rfd=2e-09, csf="--",
         giabs=1, abs_d=0.1, kp=0.603, fa=0, tau=79.5808822685997,
         b=5.25857129138963, t_star=349.788175848112, target_organs="Liver"),
    dict(cas_rn="355-46-4", analyte="Perfluorohexanesulfonic acid (PFHxS)", rfd=2e-05, csf="--",
         giabs=1, abs_d=0.1, kp=0.00025807510933, fa=1, tau=18.2982159885709,
         b=0.00198544128235, t_star=43.9157183725701, target_organs="Endocrine"),
    dict(cas_rn="307-24-4", analyte="Perfluorohexanoic acid (PFHxA)", rfd=0.0005, csf="--",
         giabs=1, abs_d=0.1, kp=0.00026862743795, fa=1, tau=6.03682726899973,
         b=0.00183109547847, t_star=14.4883854455994, target_organs="Developmental"),
    dict(cas_rn="375-95-1", analyte="Perfluorononanoic acid (PFNA)", rfd=3e-06, csf="--",
         giabs=1, abs_d=0.1, kp=0.00019883275267, fa=1, tau=41.7646407078199,
         b=0.00164748079727, t_star=100.235137698768, target_organs="Developmental"),
    dict(cas_rn="1763-23-1", analyte="Perfluorooctanesulfonic acid (PFOS)", rfd=1e-07, csf=39.5,
         giabs=1, abs_d=0.1, kp=4.68513813498e-07, fa=1, tau=66.436806668935,
         b=4.02974420391e-06, t_star=159.448336005444, target_organs="Developmental"),
    dict(cas_rn="335-67-1", analyte="Perfluorooctanoic acid (PFOA)", rfd=3e-08, csf=29300,
         giabs=1, abs_d=0.1, kp=2.157511124e-05, fa=1, tau=22.00334709304,
         b=0.00016892330463, t_star=52.8080330232961, target_organs="Developmental"),
]

SOIL = "Soil"
_SOIL_COMMON = dict(medium=SOIL, cf=1e-06, rba=1.0, fi=1.0, at_c=25550.0)

EXPOSURE_RECORDS = [
    dict(receptor="Industrial Worker", route="ingestion", ir=100, ef=250, ed=25, bw=80,
         at_n=9125, **_SOIL_COMMON),
    dict(receptor="Industrial Worker", route="dermal", sa=6032, af=0.12, ef=250, ed=25, bw=80,
         at_n=9125, **_SOIL_COMMON),
    dict(receptor="Construction Worker", route="ingestion", ir=330, ef=250, ed=1, bw=80,
         at_n=365, **_SOIL_COMMON),
    dict(receptor="Construction Worker", route="dermal", sa=6032, af=0.3, ef=250, ed=1, bw=80,
         at_n=365, **_SOIL_COMMON),
    dict(receptor="Recreational User", route="ingestion", ir=200, ef=72, ed=17, bw=39.2,
         at_n=6205, **_SOIL_COMMON),
    dict(receptor="Recreational User", route="dermal", sa=4963, af=0.2, ef=72, ed=17, bw=39.2,
         at_n=6205, **_SOIL_COMMON),
    # Resident: noncancer uses the child's own factors, cancer the age-adjusted factors.
    dict(receptor="Resident", route="ingestion", ir=200, ef=350, ed=6, bw=15, at_n=2190,
         age_adjusted_intake=36750, **_SOIL_COMMON),
    dict(receptor="Resident", route="dermal", sa=2373, af=0.2, ef=350, ed=6, bw=15, at_n=2190,
         age_adjusted_dermal=103390, **_SOIL_COMMON),
]

#: Table 6 EPCs, surface soil 0 to 0.5 foot, Site 01 (T3 SO 0-0.5 IAH1 column L).
SURFACE_SOIL_EPC = {
    "375-22-4": 0.00017,
    "335-76-2": 0.00025,
    "355-46-4": 0.00065,
    "307-24-4": 0.00015,
    "375-95-1": 0.00034,
    "1763-23-1": 0.0061,
    "335-67-1": 0.0016,
}


def toxicity() -> ToxicityLibrary:
    return ToxicityLibrary.from_records(TOX_RECORDS)


def exposure() -> ExposureLibrary:
    return ExposureLibrary.from_records(EXPOSURE_RECORDS)
