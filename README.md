# HHRA-Calc

Python engine for human health risk assessment (HHRA) calculations under the USEPA CERCLA framework.
It takes a multi-media concentration dataset, reduces it with documented rules, derives exposure point
concentrations (EPCs) using ProUCL 5.2 output (through ProUCL Ripper), and calculates cancer risk and
hazard for multiple receptors and exposure pathways. Output is a report-ready Excel workbook in RAGS Part D style.

**Status:** v0.0.2. It includes the run configuration, the duplicate resolver (R3.3), the EPC selection
rule, the input template, the toxicity and exposure-factor libraries, the RBC equations (soil and sediment
ingestion and dermal, water ingestion and dermal) and the risk module. The remaining data reduction rules,
the inhalation routes and the report writers come next.

## Workflow

1. Fill in the concentration data template (`hhra template` writes it), or import an existing
   analytical data dump (`hhra import-dump tblDataDump.xlsx -o dataset.xlsx --log log.json`).
   A data dump carries no grouping fields, so pass the project's own lookups with
   `--grouping grouping.yaml`: exposure units, depth groups, aquifer or hydrostratigraphic
   zones and temporal groups. A result can belong to several depth groups at once, since
   surface soil sits inside the mixed zone.
2. Data reduction: QC, units, duplicates, COPC screen; writes the ProUCL input files.
3. Run ProUCL 5.2, then ProUCL Ripper, on those files.
4. EPC step: reads the Ripper export; EPC = max suggested UCL, capped at the max detect.
5. Risk engine: intakes, ELCR and HQ per receptor, medium and route.
6. Report writer: formatted Excel tables.

## Decisions to date

| Topic | Decision |
| --- | --- |
| Platform | Python engine, Excel inputs, libraries and outputs; optional Streamlit UI later |
| Inputs | USEPA defaults (RSL User's Guide, RAGS A/E/F, VISL) first; California values later |
| Field duplicates | Both detects: max. Both non-detects: min. Detect beats non-detect |
| Target HQ | Asked for at each run (0.1 or 1) unless set in the run config |
| EPC | Maximum of ProUCL suggested UCLs, capped at the maximum detect |
| UCL thresholds | At least 4 detections and 10 results (ProUCL 5.2 user's guide, USEPA 2022); both configurable per run |
| Dermal criteria | Oral-to-dermal GIABS adjustment applied once |
| Target-organ HI | Reported as a separate table, where the total HI exceeds 1 |
| Rounding | Summary tables only: one significant figure for cumulative values, two for chemical rows |
| Cumulative media | Named combinations set per run; a standard set ships as the default |
| Output | Two styles: RAGS Part D tables and the Prelim_RiskCalcs style (`output.style`) |

Design spec and full data reduction rule set: the "HHRA calculator: design spec and data model" doc, and
the mapping plan from Prelim_RiskCalcs.xlsx into this engine (links in `docs/README.md`). Rule IDs (R1.1 ... R6.10) in code and `hhra/rules_default.yaml` match that doc.

## Setup

```
python -m venv .venv
.venv\Scripts\activate        # Windows  (source .venv/bin/activate on macOS/Linux)
pip install -e .[dev]
hhra template data_template.xlsx
pytest
```

## Layout

```
hhra/
  config.py            run config + THQ prompt
  rules_default.yaml   default rules (override per run in config.yaml)
  reduce/              data reduction rules
  libraries.py         toxicity and exposure-factor libraries
  rbc.py               risk-based concentrations (RSL equations solved for concentration)
  risk.py              ELCR, HQ, totals, contributions, target-organ HIs
  epc.py               EPC selection
  io/template.py       input data template
  io/datadump.py       reader for an ERPIMS-style analytical data dump
  grouping.py          project grouping fields (exposure units, depth groups, zones, time)
  grouping_example.yaml  example project grouping settings
  cli.py               `hhra` command
tests/
docs/
```
