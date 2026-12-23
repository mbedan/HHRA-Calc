# HHRA-Calc notes for Claude

- Rule IDs (R1.1 ... R6.10) come from the "Data reduction rules" tab of the design spec (docs/README.md).
  Keep code, `hhra/rules_default.yaml`, and tests keyed to those IDs, and log every row a rule changes.
- Decided by Mike: duplicates (both detects: max; both NDs: min; detect beats ND); target HQ is asked
  for at each run (0.1 or 1); EPC = max suggested ProUCL UCL, capped at the max detect.
- Equations follow the current USEPA RSL User's Guide so results can be checked against the RSL calculator.
  The engine is RBC-based like Mike's Prelim_RiskCalcs workbook: solve for a concentration per receptor,
  route and endpoint, combine routes as reciprocals, then ELCR = EPC/RBC x TR and HQ = EPC/RBC x THQ.
- Decided 2026-12-21: UCL EPCs need >= 4 detections and >= 10 results by default (ProUCL 5.2 user's guide),
  both configurable per run; the oral-to-dermal GIABS adjustment is applied once; target-organ HIs are a
  separate table; cumulative medium combinations are set per run. Keep `tests/workbook_fixtures.py` keyed to
  the workbook, and check new equations against it.
- Rounding (Mike, 2026-12-21 and 2026-12-23): cumulative risks and hazard indices, by medium and by
  receptor, print to ONE significant figure (HI 3.79 shows as 4, risk 8.7E-05 as 9E-05); chemical rows
  print to TWO. Round in the summary report tables only: the engine keeps full precision and the data,
  EPC and screening tables print what it holds.
- The tool must run for non-PFAS as well as PFAS chemicals: nothing is chemical-specific, everything is a
  CAS lookup. `tests/test_non_pfas.py` checks the RBC result against a forward intake calculation.
- The analytical data dump is bare bones (Mike, 2026-12-23): site, exposure area, depth group
  (surface soil 0 to 0.5, 0 to 1 or 0 to 2 ft; mixed-zone soil 0 to 10 or 0 to 15 ft), aquifer or
  hydrostratigraphic zone and temporal group are project-specific lookups in `hhra/grouping.py`, never
  hard-coded. A result can belong to several depth groups at once. Sample-name suffixes (_EMAX, _DIOX, FF,
  B) record the analytical method, so names in one sample event are pooled; a field duplicate with no
  normal sample is kept as a regular sample; R-qualified results are dropped (R2.1).
- Run `pytest` before pushing.
