"""Command line entry point: `hhra <command>`."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .io.template import build_template


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="hhra", description="HHRA-Calc command line")
    sub = parser.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("template", help="Write the concentration data input template")
    t.add_argument("path", nargs="?", default="data_template.xlsx")

    d = sub.add_parser("import-dump", help="Read an ERPIMS-style data dump into the input schema")
    d.add_argument("path", help="The dump workbook")
    d.add_argument("-o", "--out", default="dataset.xlsx", help="Where to write the dataset")
    d.add_argument("--log", default=None, help="Where to write the reduction log (JSON)")
    d.add_argument("--sheet", default=0, help="Sheet name or index")
    d.add_argument("--grouping", default=None,
                   help="Project grouping settings (exposure units, depth groups, zones, "
                        "temporal groups); see hhra/grouping_example.yaml")
    d.add_argument("--ignore-best-result", action="store_true",
                   help="Judge splits on the values alone, ignoring the dump's reportable flag")
    d.add_argument("--no-reduce", action="store_true", help="Skip the duplicate rule (R3.3)")

    args = parser.parse_args(argv)
    if args.cmd == "template":
        print(f"Wrote {build_template(args.path)}")
    elif args.cmd == "import-dump":
        _import_dump(args)


def _import_dump(args: argparse.Namespace) -> None:
    from .grouping import Grouping
    from .io.datadump import read_dump
    from .reduce.duplicates import resolve_duplicates

    sheet = int(args.sheet) if str(args.sheet).isdigit() else args.sheet
    flag = None if args.ignore_best_result else "BEST_RESULT"
    grouping = Grouping.from_yaml(args.grouping) if args.grouping else None
    data, log = read_dump(args.path, sheet=sheet, grouping=grouping, reportable_column=flag)
    print(f"Read {len(data):,} results from {args.path}")
    if not args.no_reduce:
        data, dup_log = resolve_duplicates(data, prefer_reportable=not args.ignore_best_result)
        log += dup_log
        resolved = sum(1 for e in dup_log if e.get("action") == "resolved duplicate")
        print(f"Resolved {resolved:,} duplicate groups (R3.3); {len(data):,} results remain")
    data.to_excel(args.out, index=False, sheet_name="Data")
    print(f"Wrote {args.out}")
    if args.log:
        Path(args.log).write_text(json.dumps(log, indent=2, default=str), encoding="utf-8")
        print(f"Wrote {args.log} ({len(log):,} entries)")


if __name__ == "__main__":
    main()
