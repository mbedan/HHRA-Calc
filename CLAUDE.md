# HHRA-Calc notes for Claude

- Rule IDs (R1.1 ... R7.9) come from the "Data reduction rules" tab of the design spec (docs/README.md).
  Keep code, `hhra/rules_default.yaml`, and tests keyed to those IDs, and log every row a rule changes.
- Decided by Mike: duplicates (both detects: max; both NDs: min; detect beats ND); target HQ is asked
  for at each run (0.1 or 1); EPC = max suggested ProUCL UCL, capped at the max detect.
- COPC selection (section 7) is a separate step that runs only after the HHRA dataset is prepared;
  by default every detected analyte is a COPC and the screen is optional (the app asks).
- Equations follow the current USEPA RSL User's Guide so results can be checked against the RSL calculator.
- Run `pytest` before pushing.
