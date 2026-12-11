# HHRA-Calc notes for Claude

- Rule IDs (R1.1 ... R6.10) come from the "Data reduction rules" tab of the design spec (docs/README.md).
  Keep code, `hhra/rules_default.yaml`, and tests keyed to those IDs, and log every row a rule changes.
- Decided by Mike: duplicates (both detects: max; both NDs: min; detect beats ND); target HQ is asked
  for at each run (0.1 or 1); EPC = max suggested ProUCL UCL, capped at the max detect.
- Equations follow the current USEPA RSL User's Guide so results can be checked against the RSL calculator.
- Run `pytest` before pushing.
