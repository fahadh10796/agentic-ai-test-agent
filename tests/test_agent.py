"""Unit tests (stdlib unittest): python3 -m unittest discover -s tests -v"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent import TestAgent, build_registry  # noqa: E402
from agent.agent import DEFAULT_GOAL  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class TestToolRegistry(unittest.TestCase):
    def test_tools_are_mcp_shaped(self):
        tools = build_registry().list_tools()
        self.assertEqual(
            [t["name"] for t in tools],
            [
                "publish_event",
                "query_db",
                "call_enquiry_api",
                "check_alarm",
                "check_metric",
            ],
        )
        for tool in tools:
            self.assertTrue(tool["description"])
            self.assertEqual(tool["input_schema"]["type"], "object")
            self.assertIn("properties", tool["input_schema"])

    def test_missing_required_field_is_rejected(self):
        with self.assertRaises(ValueError):
            build_registry().call("query_db", {})

    def test_unknown_tool_is_rejected(self):
        with self.assertRaises(KeyError):
            build_registry().call("no_such_tool", {})

    def test_unknown_scenario_is_rejected(self):
        with self.assertRaises(ValueError):
            build_registry("no-such-scenario")


class TestAgentScenarios(unittest.TestCase):
    def test_happy_path_passes_every_assertion(self):
        report = TestAgent(scenario="happy").run(DEFAULT_GOAL)
        self.assertTrue(report.passed, report.to_markdown())
        self.assertEqual(report.verdict, "PASS")
        self.assertEqual(len(report.assertions), 12)
        tools_used = [step.tool for step in report.steps]
        self.assertEqual(
            tools_used,
            [
                "publish_event",
                "query_db",
                "call_enquiry_api",
                "check_alarm",
                "check_metric",
            ],
        )

    def test_bad_event_fails_with_alarm_evidence(self):
        report = TestAgent(scenario="bad-event").run(DEFAULT_GOAL)
        self.assertFalse(report.passed)
        failed = {a.name for a in report.assertions if not a.passed}
        self.assertIn("event stored in database", failed)
        self.assertIn("no critical alarms", failed)
        alarm_step = next(s for s in report.steps if s.tool == "check_alarm")
        self.assertEqual(alarm_step.output["count"], 1)
        self.assertEqual(
            alarm_step.output["active_alarms"][0]["name"],
            "event_validation_failed",
        )

    def test_missing_event_fails_without_alarm(self):
        # The dangerous case: publish is acknowledged, nothing alarms,
        # yet the event never lands. Only end-to-end checks catch it.
        report = TestAgent(scenario="missing-event").run(DEFAULT_GOAL)
        self.assertFalse(report.passed)
        by_name = {a.name: a for a in report.assertions}
        self.assertTrue(by_name["publish accepted by broker"].passed)
        self.assertTrue(by_name["no critical alarms"].passed)
        self.assertFalse(by_name["event stored in database"].passed)
        self.assertFalse(by_name["enquiry API status code"].passed)
        # Polling evidence: all attempts are recorded.
        polls = [s for s in report.steps if s.tool == "query_db"]
        self.assertEqual(len(polls), 3)


class TestReport(unittest.TestCase):
    def test_json_and_markdown_evidence(self):
        report = TestAgent(scenario="happy").run(DEFAULT_GOAL)
        data = json.loads(report.to_json())
        self.assertEqual(data["verdict"], "PASS")
        self.assertEqual(data["summary"]["assertions_failed"], 0)
        markdown = report.to_markdown()
        self.assertIn("# Test evidence report — PASS", markdown)
        self.assertIn("db.customer_id", markdown)

    def test_write_creates_both_files(self):
        report = TestAgent(scenario="happy").run(DEFAULT_GOAL)
        with tempfile.TemporaryDirectory() as tmp:
            json_path, md_path = report.write(tmp)
            self.assertTrue(json_path.exists())
            self.assertTrue(md_path.exists())
            self.assertEqual(json.loads(json_path.read_text())["verdict"], "PASS")


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "agent", *args],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
        )

    def test_cli_happy_path_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli("run", "--goal", DEFAULT_GOAL, "--output-dir", tmp)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Verdict: PASS", result.stdout)
            self.assertTrue((Path(tmp) / "report.json").exists())
            self.assertTrue((Path(tmp) / "report.md").exists())

    def test_cli_failing_scenario_exits_one(self):
        result = self.run_cli(
            "run", "--scenario", "missing-event", "--no-write"
        )
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Verdict: FAIL", result.stdout)


if __name__ == "__main__":
    unittest.main()
