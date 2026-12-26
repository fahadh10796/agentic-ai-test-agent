"""Evidence report: the agent's verdict, as JSON and as Markdown."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Assertion:
    name: str
    expected: Any
    actual: Any
    passed: bool


@dataclass
class Step:
    step: int
    action: str
    tool: str
    input: dict[str, Any]
    output: dict[str, Any]


@dataclass
class Report:
    goal: str
    scenario: str
    plan: list[str]
    steps: list[Step] = field(default_factory=list)
    assertions: list[Assertion] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return bool(self.assertions) and all(a.passed for a in self.assertions)

    @property
    def verdict(self) -> str:
        return "PASS" if self.passed else "FAIL"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["verdict"] = self.verdict
        data["summary"] = {
            "assertions_total": len(self.assertions),
            "assertions_passed": sum(1 for a in self.assertions if a.passed),
            "assertions_failed": sum(1 for a in self.assertions if not a.passed),
        }
        return data

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    def to_markdown(self) -> str:
        lines = [
            f"# Test evidence report — {self.verdict}",
            "",
            f"- **Goal:** {self.goal}",
            f"- **Scenario:** `{self.scenario}`",
            f"- **Assertions:** "
            f"{sum(1 for a in self.assertions if a.passed)}/{len(self.assertions)} passed",
            "",
            "## Plan",
            "",
        ]
        lines += [f"{i}. {item}" for i, item in enumerate(self.plan, start=1)]
        lines += ["", "## Steps (tool calls)", ""]
        for step in self.steps:
            lines += [
                f"### {step.step}. {step.action} (`{step.tool}`)",
                "",
                f"- Input: `{json.dumps(step.input)}`",
                f"- Output: `{json.dumps(step.output)}`",
                "",
            ]
        lines += [
            "## Assertions",
            "",
            "| Assertion | Expected | Actual | Result |",
            "|---|---|---|---|",
        ]
        for assertion in self.assertions:
            result = "PASS" if assertion.passed else "**FAIL**"
            lines.append(
                f"| {assertion.name} | `{assertion.expected}` "
                f"| `{assertion.actual}` | {result} |"
            )
        lines.append("")
        return "\n".join(lines)

    def write(self, output_dir: str | Path) -> tuple[Path, Path]:
        """Write ``report.json`` and ``report.md``; return their paths."""
        directory = Path(output_dir)
        directory.mkdir(parents=True, exist_ok=True)
        json_path = directory / "report.json"
        md_path = directory / "report.md"
        json_path.write_text(self.to_json() + "\n", encoding="utf-8")
        md_path.write_text(self.to_markdown(), encoding="utf-8")
        return json_path, md_path
