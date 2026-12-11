"""Command line entry point: `hhra <command>`."""
from __future__ import annotations

import argparse

from .io.template import build_template


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="hhra", description="HHRA-Calc command line")
    sub = parser.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("template", help="Write the concentration data input template")
    t.add_argument("path", nargs="?", default="data_template.xlsx")
    args = parser.parse_args(argv)
    if args.cmd == "template":
        print(f"Wrote {build_template(args.path)}")


if __name__ == "__main__":
    main()
