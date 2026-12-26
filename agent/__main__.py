"""CLI: ``python3 -m agent run --goal "..." [--scenario happy|bad-event|missing-event]``.

Exit code is 0 on PASS and 1 on FAIL, so the agent can gate a CI job.
"""

from __future__ import annotations

import argparse
import sys

from .agent import DEFAULT_GOAL, TestAgent
from .tools import SCENARIOS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent",
        description="Agentic AI test agent: verify an event end to end and report evidence.",
    )
    subparsers = parser.add_subparsers(dest="command")
    run = subparsers.add_parser("run", help="run one end-to-end verification")
    run.add_argument("--goal", default=DEFAULT_GOAL, help="plain-language test goal")
    run.add_argument(
        "--scenario",
        choices=SCENARIOS,
        default="happy",
        help="happy (default), bad-event (validation rejects it) or "
        "missing-event (silently dropped downstream)",
    )
    run.add_argument(
        "--output-dir",
        default="output",
        help="where to write report.json and report.md (default: output/)",
    )
    run.add_argument(
        "--no-write",
        action="store_true",
        help="print the report only; do not write files",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command != "run":
        build_parser().print_help()
        return 2

    report = TestAgent(scenario=args.scenario).run(args.goal)

    print(f"Goal:     {report.goal}")
    print(f"Scenario: {report.scenario}")
    print("Plan:")
    for index, item in enumerate(report.plan, start=1):
        print(f"  {index}. {item}")
    print("Assertions:")
    for assertion in report.assertions:
        mark = "PASS" if assertion.passed else "FAIL"
        print(
            f"  [{mark}] {assertion.name}: "
            f"expected={assertion.expected!r} actual={assertion.actual!r}"
        )
    passed = sum(1 for a in report.assertions if a.passed)
    print(f"Verdict: {report.verdict} ({passed}/{len(report.assertions)} assertions passed)")

    if not args.no_write:
        json_path, md_path = report.write(args.output_dir)
        print(f"Evidence: {json_path} and {md_path}")

    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
